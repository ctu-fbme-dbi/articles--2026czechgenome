# Open aggregation script

`aggregate_allele_frequencies.py` computes the cohort allele statistics that CzechGenome releases for
each variant: allele count (AC), allele number (AN), allele frequency (AF) and homozygote count (HC).
Its input is a set of single-sample DeepVariant gVCFs and a table with the declared sex of each sample.

The script is an **independent, minimal reimplementation** of the aggregation algorithm. It uses
only the public [Hail](https://hail.is) API. It is **not** the source code of Floxgen AGG, the
software that built the CzechGenome datasets; that software is proprietary to DNAi s.r.o. (see the
article's Conflict of Interest). Everything outside the allele statistics is deliberately left out:
annotation, database export, subgroup statistics and pipeline orchestration.

## Algorithm

1. Combine the gVCFs into a Hail VariantDataset (VDS combiner, GRCh38).
2. Split multi-allelic sites and densify to a MatrixTable.
3. For each genotype, depth is the DP of a variant call or the MIN_DP of a reference block. Quality is GQ.
4. Set sex-chromosome ploidy from the declared sex, as in gnomAD:
   - on the non-PAR parts of X and Y, male genotypes become haploid and male heterozygous genotypes missing;
   - all female chrY genotypes become missing.
5. Keep a genotype if depth ≥ `--min-dp` and GQ ≥ `--min-gq`. A missing value does not fail the filter. A removed genotype counts towards no statistic.
6. Compute the statistics and write the variants with AC > 0:
   - AC = alternate alleles;
   - AN = called alleles (2 per diploid and 1 per haploid genotype);
   - AF = AC / AN;
   - HC = diploid homozygous-alternate genotypes.

## Parameters used for CzechGenome v2.2

- Healthy reference panel, dataset `17943173225813350758`.
- 1,570 samples: 1,075 M, 495 F.
- `--min-dp 20 --min-gq 20`.
- GRCh38, Hail 0.2.140.

## Usage

```bash
python aggregate_allele_frequencies.py --gvcfs gvcfs.txt --samples samples.tsv \
    --out stats.tsv --work /scratch/agg [--intervals chr22] [--min-dp 20] [--min-gq 20]
```

- `gvcfs.txt`: one bgzipped, tabix-indexed gVCF path per line. The sample name is taken from the gVCF header.
- `samples.tsv`: tab-separated, with header `sample_id  sex`, where sex is `M` or `F`.
- Output: tab-separated `variant_id  AC  AN  AF  HC`. `variant_id` is `chrom-pos-ref-alt` without the `chr` prefix, as in the CzechGenome API. AF is printed with 5 significant digits.

The public image `hailgenetics/hail:0.2.140` is sufficient, for example:

```bash
docker run --rm -e PYSPARK_SUBMIT_ARGS="--driver-memory 400g --master local[96] pyspark-shell" \
  -v /path/to/gvcfs:/data/gvcfs:ro -v $PWD:/work hailgenetics/hail:0.2.140 \
  python3 /work/aggregate_allele_frequencies.py --gvcfs /work/gvcfs.txt --samples /work/samples.tsv \
  --out /work/stats.tsv --work /work/run
```

## Validation

The script was run on chromosome 22 of the 1,570 v2.2 samples, using the public image above.

- Its output was compared with every chromosome-22 allele of the released v2.2 dataset.
- Both contain the same **649,781 alleles**.
- AC, AN and HC are identical for every allele. The released AF equals AC/AN of the script exactly.

The comparison against the released data used the public CzechGenome dataset export for chromosome 22.

## Licence

MIT, as the rest of this repository.
