"""Minimal client for the public CzechGenome GraphQL API.

The API is a gnomAD-browser-style endpoint that serves the *already-aggregated*
CzechGenome results: cohort/dataset metadata and per-variant / per-gene /
per-region allele frequencies (Czech cohort + gnomAD v4 + 1000 Genomes).

Endpoint : https://czechgenome.cz:45502/graphql
Auth     : a guest Bearer token (read-only). Set env var ``CG_TOKEN`` to
           override the bundled public guest token.

Datasets (``dataset_id`` values are the underlying index ids):
    17943173225813350758  healthy reference panel       v2.2, 1570 WGS  <- primary panel
    17661357189059001598  lung-cancer screening cohort  v1.0, 403 WGS

Only the standard library + ``requests`` are required.
"""
from __future__ import annotations

import base64
import json
import os
import time
import warnings
from typing import Any, Dict, List, Optional

import requests

try:  # keep import-time noise down when TLS verification is disabled
    import urllib3

    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
except Exception:  # pragma: no cover
    pass

ENDPOINT = os.environ.get("CG_ENDPOINT", "https://czechgenome.cz:45502/graphql")

# Public guest token shipped with the CzechGenome publication (read-only, GUEST
# role). Override via the CG_TOKEN environment variable if you have your own.
DEFAULT_GUEST_TOKEN = (
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9."
    "eyJ1c2VyX2luZm8iOnsibmFtZSI6IkdVRVNUIiwidXNlcl9pZCI6IkdVRVNUIiwicm9sZXMiOlsiR1VFU1QiXX0s"
    "ImV4cCI6MTc4NDgwNzk2M30."
    "PysorEYRnkHX_zd-aMJOUUbi5tY0bkUAh5XpDDACRd4"
)

# Dataset ids.
HEALTHY = "17943173225813350758"  # dataset v2.2, 1570 WGS healthy reference panel
LUNG = "17661357189059001598"     # ~403 WGS lung-cancer screening cohort

# Population-source keys returned by the API (the "population_source" field).
CZ = "frequencies_genome_allele_stats"        # Czech cohort (WGS)
CZ_EXOME = "frequencies_exome_allele_stats"    # Czech exome stats (usually empty)
GNOMAD_GENOME = "frequencies_gnomad"           # gnomAD v4 genomes
GNOMAD_EXOME = "frequencies_gnomad_exom"       # gnomAD v4 exomes
ONEKG = "frequencies_oneKg"                    # 1000 Genomes

PATHOGENIC_TERMS = {"pathogenic", "likely pathogenic"}


class AuthError(RuntimeError):
    """The API rejected our credentials. Retrying will not help."""


def token_expiry(token: str) -> Optional[int]:
    """Unix expiry timestamp from a JWT payload, or None if it cannot be read.

    The payload is only base64url-encoded, not encrypted, so this needs no key and no
    third-party JWT library.
    """
    try:
        payload = token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        exp = json.loads(base64.urlsafe_b64decode(payload)).get("exp")
        return int(exp) if exp is not None else None
    except Exception:  # noqa: BLE001 - a malformed token is simply "unknown expiry"
        return None


def token_is_expired(token: str, skew: int = 0) -> bool:
    exp = token_expiry(token)
    return exp is not None and time.time() + skew >= exp


class CzechGenomeAPI:
    """Thin GraphQL wrapper with retry/backoff (the host can be slow)."""

    def __init__(self, token: Optional[str] = None, timeout: int = 120,
                 verify_tls: bool = False):
        self.token = token or os.environ.get("CG_TOKEN") or DEFAULT_GUEST_TOKEN
        if token_is_expired(self.token):
            exp = time.strftime("%Y-%m-%d", time.gmtime(token_expiry(self.token)))
            warnings.warn(
                f"The CzechGenome bearer token expired on {exp}; the API will answer every "
                "request with HTTP 403. Set the CG_TOKEN environment variable to a current "
                "token, or request one from the portal at https://czechgenome.cz.",
                RuntimeWarning, stacklevel=2)
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
        })
        self.session.verify = verify_tls

    def query(self, query: str, variables: Optional[Dict[str, Any]] = None,
              retries: int = 4) -> Dict[str, Any]:
        """Run a GraphQL query, returning the ``data`` object. Raises on errors."""
        payload = {"query": query, "variables": variables or {}}
        last_exc: Optional[Exception] = None
        for attempt in range(retries):
            try:
                r = self.session.post(ENDPOINT, json=payload, timeout=self.timeout)
                if r.status_code in (401, 403):
                    exp = token_expiry(self.token)
                    when = time.strftime("%Y-%m-%d", time.gmtime(exp)) if exp else "unknown"
                    raise AuthError(
                        f"CzechGenome API refused the request (HTTP {r.status_code}). The "
                        f"bearer token in use expires/expired on {when}. Set CG_TOKEN to a "
                        "current token; see the repository README.")
                r.raise_for_status()
                body = r.json()
                if body.get("errors"):
                    raise RuntimeError(f"GraphQL errors: {body['errors']}")
                return body["data"]
            except AuthError:
                raise            # credentials will not fix themselves; fail fast
            except Exception as exc:  # noqa: BLE001 - retry any transient failure
                last_exc = exc
                time.sleep(2 * (attempt + 1))
        raise last_exc if last_exc else RuntimeError("query failed")

    # -- convenience queries -------------------------------------------------

    def dataset_list(self) -> List[Dict[str, Any]]:
        q = "query{datasetList{dataset_id reference_genome}}"
        return self.query(q)["datasetList"]

    def dataset(self, dataset_id: str) -> Dict[str, Any]:
        q = """query($d:String!){dataset(dataset_id:$d){
          dataset_id dataset_name version reference_genome
          num_of_samples num_of_samples_xx num_of_samples_xy
          variant_count gene_count public}}"""
        return self.query(q, {"d": dataset_id})["dataset"]

    #: variant fields used for gene/region browsing (Czech frequencies inline)
    _VARIANT_FIELDS = """
        variant_id ref alt rsids clinical_significance
        transcript_consequence_major{consequence gene_symbol}
        czechgenome_genome_frequencies{population_subtype
          allele_stats{allele_count allele_number allele_frequency homozygote_count}}
    """

    def gene_variants(self, gene_symbol: str, dataset_id: str = HEALTHY) -> List[Dict[str, Any]]:
        """All variants annotated to a gene, with inline Czech allele stats."""
        q = ("query($g:String!,$d:String!){gene(gene_symbol:$g,dataset_id:$d){"
             "gene_id gene_symbol chrom start stop variants{" + self._VARIANT_FIELDS + "}}}")
        g = self.query(q, {"g": gene_symbol, "d": dataset_id})["gene"]
        return (g or {}).get("variants") or []

    def region_count(self, chrom: str, start: int, stop: int,
                     dataset_id: str = HEALTHY) -> int:
        q = ("query($c:String!,$s:Int!,$e:Int!,$d:String!){"
             "regionCount(chrom:$c,start:$s,stop:$e,dataset_id:$d)}")
        return self.query(q, {"c": chrom, "s": start, "e": stop, "d": dataset_id})["regionCount"]

    def variant_detail(self, variant_id: str, dataset_id: str = HEALTHY) -> Optional[Dict[str, Any]]:
        """Full per-variant record incl. gnomAD/1000G population frequencies."""
        q = """query($v:String!,$d:String!){variant(variant_id:$v,dataset_id:$d){
          variant_id chrom pos ref alt rsids clinical_significance gene_symbols
          population_frequencies{population_source populations{
            population_subtype allele_stats{allele_count allele_number allele_frequency homozygote_count}}}}}"""
        return self.query(q, {"v": variant_id, "d": dataset_id})["variant"]


# --- small helpers for working with the frequency payloads ------------------

def allele_stats(pop_list: Optional[List[Dict[str, Any]]], subtype: str = "all") -> Dict[str, Any]:
    """Pick one population_subtype's allele_stats from a list of Population."""
    for p in pop_list or []:
        if p.get("population_subtype") == subtype:
            return p.get("allele_stats") or {}
    return {}


def source_stats(population_frequencies: Optional[List[Dict[str, Any]]],
                 population_source: str, subtype: str = "all") -> Dict[str, Any]:
    """From variant_detail().population_frequencies pick a source + subtype."""
    for grp in population_frequencies or []:
        if grp.get("population_source") == population_source:
            return allele_stats(grp.get("populations"), subtype)
    return {}


def is_snv(ref: str, alt: str) -> bool:
    return len(ref) == 1 and len(alt) == 1


def is_transition(ref: str, alt: str) -> bool:
    return (ref + alt) in {"AG", "GA", "CT", "TC"}


def has_pathogenic(clinical_significance: Optional[List[str]]) -> bool:
    terms = {s.lower() for s in (clinical_significance or [])}
    return bool(terms & PATHOGENIC_TERMS)


def smoke_check() -> int:
    """Verify the bundled/CG_TOKEN credentials still work. Returns a process exit code.

    Run as ``python cg_api.py`` before relying on the notebooks: the guest token shipped
    with the paper carries an expiry date, and once it passes every query returns 403.
    """
    api = CzechGenomeAPI()
    exp = token_expiry(api.token)
    when = time.strftime("%Y-%m-%d", time.gmtime(exp)) if exp else "unknown"
    print(f"endpoint : {ENDPOINT}")
    print(f"token    : expires {when}"
          + ("  << EXPIRED" if token_is_expired(api.token) else ""))
    try:
        datasets = api.dataset_list()
    except Exception as exc:  # noqa: BLE001 - this is the reporting path
        print(f"FAILED   : {type(exc).__name__}: {exc}")
        print("\nSet CG_TOKEN to a current token and re-run:")
        print('  CG_TOKEN="<jwt>" python cg_api.py')
        return 1
    print(f"OK       : {len(datasets)} dataset(s) reachable")
    for d in datasets:
        print(f"           {d.get('dataset_id')}  {d.get('reference_genome')}")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(smoke_check())
