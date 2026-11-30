# CzechGenome — reproducible analysis via the public GraphQL API

Companion code for the CzechGenome publication. Two Jupyter notebooks reproduce the
core analyses **entirely against the public CzechGenome GraphQL API**, using only the
already-aggregated results the API serves — no access to the internal database is
required.

| Notebook | What it does |
|---|---|
| [`notebooks/01_variant_analysis.ipynb`](notebooks/01_variant_analysis.ipynb) | The project's variant-discovery and population-genetics analysis: cohort overview, the published genome-wide discovery numbers, the methodology (variant-class & AF spectrum, Ti/Tv, novelty, AFD vs combined gnomAD-NFE) reproduced over the ACMG SF gene panel, and — reproduced in full against the API — validation against known Central-European/Slavic **founder mutations** plus clinically actionable founder frequencies. |
| [`notebooks/02_acmg_verification.ipynb`](notebooks/02_acmg_verification.ipynb) | Independent verification of the ACMG SF v3.2 secondary-findings results (43/1,570 carriers; 44 findings across 38 variants) by reconciling each finding against the API. |

## The API

- **Endpoint:** `https://czechgenome.cz:45502/graphql`
- **Auth:** a read-only **guest** bearer token (JWT, `GUEST` role, public datasets only).
  `cg_api.py` fetches a fresh one automatically from the portal's public
  `https://czechgenome.cz:45502/auth/guest_token` endpoint (the same token the web browser uses
  for anonymous visitors) and renews it when it expires, so no account or token setup is needed.
  To use your own token instead, set the `CG_TOKEN` environment variable. Check connectivity
  before you start:

  ```bash
  python cg_api.py          # fetches a guest token and lists the reachable datasets
  ```
- It is a [gnomAD-browser](https://gnomad.broadinstitute.org/)-style API: you query by
  `dataset`, `gene`, `region`, or `variant`. Two aggregated cohorts are exposed:
  - `17943173225813350758` — healthy reference panel, dataset **v2.2** (1,570 WGS: 495 XX / 1,075 XY) — the primary panel used here.
  - `17661357189059001598` — lung-cancer screening cohort, dataset v1.0 (403 WGS).

> [!NOTE]
> The notebooks and `data/` files target healthy-panel dataset **v2.2**
> (`17943173225813350758`), which supersedes the earlier healthy-panel release used in
> preliminary drafts.

Each variant carries Czech-cohort allele statistics plus gnomAD v4 (genome + exome) and
1000 Genomes phase-3 frequencies.

A full reference of every query and mutation — parameters, return types, required role,
and example queries — is in [`api/czechgenome-api.md`](api/czechgenome-api.md) (also
available as [`api/czechgenome-api.html`](api/czechgenome-api.html)), generated from the
introspected schema in [`api/czechgenome.graphql`](api/czechgenome.graphql).

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
jupyter lab           # or: jupyter notebook
```

Then open the notebooks in `notebooks/` and *Run All*. They are shipped without stored
outputs; running them regenerates the tables and figures.

```
.
├── cg_api.py                       # thin GraphQL client + frequency helpers
├── aggregation/
│   ├── aggregate_allele_frequencies.py  # open recomputation of AC/AN/AF/HC from gVCFs
│   └── README.md                   # algorithm, parameters and validation
├── api/
│   ├── czechgenome.graphql         # introspected GraphQL schema
│   ├── czechgenome-api.md          # API reference (Markdown)
│   └── czechgenome-api.html        # API reference (standalone HTML)
├── notebooks/
│   ├── 01_variant_analysis.ipynb
│   └── 02_acmg_verification.ipynb
├── data/
│   ├── acmg_sf_v32_genes.csv       # the 81 ACMG SF v3.2 genes (browse target)
│   ├── founder_panel.csv           # known founder/control variants for validation
│   ├── curated_clinical.csv        # curated clinically-actionable founder alleles
│   └── acmg_findings.csv           # the 38 unique P/LP secondary-finding variants to verify
├── requirements.txt
└── README.md
```

## Method conventions

Matching the publication: *observed* = Czech allele count > 0; *singleton* = allele
count == 1; *rare* = AF < 1%; *common* = AF ≥ 5%; *well-powered* = allele number ≥
0.8 × max; SNV/indel classified from REF/ALT length; **combined gnomAD-NFE AF** =
(nfeAc_genome + nfeAc_exome) / (nfeAn_genome + nfeAn_exome); AFD concordance = Pearson r
on log10 AF.

## Scope & limitations

- The public API is designed for **browsing aggregated results** by gene / region /
  variant, not for genome-wide scans over all ~46 M variants. Notebook 1 therefore
  reports the genome-wide totals from dataset metadata and **demonstrates the
  methodology over the ACMG SF gene panel**. Genome-wide summary statistics (e.g.
  ~44.0% singletons, Ti/Tv ≈ 2.06, ~15.5% novel vs gnomAD, AFD r = 0.98) are those
  reported in the paper.
- The API exposes ClinVar `clinical_significance` as a flat term list — with no review
  status (stars) and no OMIM condition links. It therefore **cannot** reproduce the
  secondary-findings *validity tier* (HIGH/MEDIUM) or the *disease-aware OMIM gate*;
  those are part of the offline interpreter used to produce the findings.
- Population comparisons must use **combined** gnomAD genome+exome NFE; the genome-only
  denominator is far smaller and inflates fold-changes at the low-frequency floor.

## How to cite

Please cite the CzechGenome article and, when you use this code, the archived software release
on Zenodo (DOI: *added with the first release*). Citation metadata are in
[`CITATION.cff`](CITATION.cff) (GitHub: "Cite this repository"). The datasets have their own
Zenodo records: healthy reference panel v2.2
([10.5281/zenodo.24699050](https://doi.org/10.5281/zenodo.24699050)) and lung-cancer-screening
cohort v1.0 ([10.5281/zenodo.24699108](https://doi.org/10.5281/zenodo.24699108)). The DOIs are
reserved and become active when the records are published.

## License

- **Code, notebooks and documentation:** [MIT License](LICENSE) — Copyright (c) 2026 The
  CzechGenome authors.
- **CzechGenome data** (everything the API returns, and `data/acmg_findings.csv`): property of IMTM, Palacký University Olomouc; academic and
  non-commercial research use only, commercial use requires a license agreement with IMTM. See
  [`DATA_USE_TERMS.md`](DATA_USE_TERMS.md). Contact: [www.imtm.cz](https://www.imtm.cz) |
  info@imtm.cz.
