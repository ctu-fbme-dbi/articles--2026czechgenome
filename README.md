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
- **Auth:** a read-only **guest** bearer token (JWT, `GUEST` role). It is bundled in
  `cg_api.py` as the default so the notebooks run out of the box. To use your own token,
  set the `CG_TOKEN` environment variable.

> [!IMPORTANT]
> **The bundled guest token carries an expiry date, and the one shipped here expired on
> 2026-07-23.** Once it lapses the API answers every request with HTTP 403 and the
> notebooks cannot run. Check before you start:
>
> ```bash
> python cg_api.py          # prints the token expiry and tries one live query
> ```
>
> If it reports `EXPIRED`, request a current guest token from
> [czechgenome.cz](https://czechgenome.cz) and pass it through the environment:
>
> ```bash
> CG_TOKEN="<jwt>" python cg_api.py
> CG_TOKEN="<jwt>" jupyter lab
> ```
>
> Maintainers: re-issue the bundled token and re-run `python cg_api.py` before every
> release, and treat a non-zero exit as release-blocking.
- It is a [gnomAD-browser](https://gnomad.broadinstitute.org/)-style API: you query by
  `dataset`, `gene`, `region`, or `variant`. Two aggregated cohorts are exposed:
  - `17943173225813350758` — healthy reference panel, dataset **v2.2** (1,570 WGS: 495 XX / 1,075 XY) — the primary panel used here.
  - `17661357189059001598` — lung-cancer screening cohort, dataset v1.0 (403 WGS).

> [!NOTE]
> The notebooks and `data/` files target healthy-panel dataset **v2.2**
> (`17943173225813350758`), which supersedes the earlier healthy-panel release used in
> preliminary drafts. They have not yet been executed against v2.2: run them once v2.2 is public on
> the portal and a current guest token is set (see above).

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

## License

Released under the [MIT License](LICENSE) — Copyright (c) 2026 The CzechGenome authors.
