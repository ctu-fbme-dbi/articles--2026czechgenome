#!/usr/bin/env python3
"""Cohort allele statistics (AC, AN, AF, HC) from single-sample gVCFs, as released in CzechGenome.

An independent, minimal reimplementation of the aggregation behind the CzechGenome datasets, written
with the public Hail API only (it is not the source code of the aggregation software used to build
the database). Steps:

  1. combine the gVCFs into a Hail VariantDataset (VDS combiner, GRCh38);
  2. split multi-allelic sites, densify to a MatrixTable;
  3. per genotype: depth = DP of a variant call, or MIN_DP of a reference block; quality = GQ;
  4. sex-chromosome ploidy from the declared sex (as in gnomAD): on non-PAR X/Y, male calls become
     haploid and male heterozygous calls missing; all female chrY calls become missing;
  5. a genotype is kept if depth >= --min-dp and GQ >= --min-gq (a missing value does not fail the
     filter); a removed genotype contributes to no statistic;
  6. AC = alternate alleles, AN = called alleles (2 per diploid, 1 per haploid call),
     AF = AC / AN, HC = diploid homozygous-alternate genotypes; variants with AC > 0 are written.

CzechGenome v2.2 used --min-dp 20 --min-gq 20 on the 1,570 samples of the release, Hail 0.2.140.

Usage:
  aggregate_allele_frequencies.py --gvcfs gvcfs.txt --samples samples.tsv --out stats.tsv \
      --work /scratch/agg [--intervals chr22] [--min-dp 20] [--min-gq 20]
  gvcfs.txt   one bgzipped, tabix-indexed gVCF path per line (sample name = gVCF header name)
  samples.tsv tab-separated with header: sample_id, sex (M or F)
"""
import argparse
import os

import hail as hl


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--gvcfs", required=True)
    ap.add_argument("--samples", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--work", required=True, help="directory for the VDS and temporary files")
    ap.add_argument("--intervals", nargs="*", help="e.g. chr22 (default: whole genome)")
    ap.add_argument("--min-dp", type=int, default=20)
    ap.add_argument("--min-gq", type=int, default=20)
    a = ap.parse_args()

    hl.init(tmp_dir=os.path.join(a.work, "tmp"), default_reference="GRCh38")
    vds_path = os.path.join(a.work, "combined.vds")
    if not hl.hadoop_exists(vds_path):
        gvcfs = [line.strip() for line in open(a.gvcfs) if line.strip()]
        intervals = [hl.eval(hl.parse_locus_interval(i)) for i in a.intervals] if a.intervals else None
        hl.vds.new_combiner(output_path=vds_path, temp_path=os.path.join(a.work, "tmp"), gvcf_paths=gvcfs,
                            reference_genome="GRCh38", intervals=intervals,
                            use_genome_default_intervals=intervals is None).run()

    vds = hl.vds.read_vds(vds_path)
    if "LPL" in vds.variant_data.entry:  # not needed downstream; avoids a split_multi failure on haploid calls
        vds.variant_data = vds.variant_data.drop("LPL")
    mt = hl.vds.to_dense_mt(hl.vds.split_multi(vds))

    samples = hl.import_table(a.samples, key="sample_id")
    mt = mt.filter_cols(hl.is_defined(samples[mt.s]))
    mt = mt.annotate_cols(sex=samples[mt.s].sex)

    loc, gt = mt.locus, mt.GT
    non_par = loc.in_x_nonpar() | loc.in_y_nonpar()
    gt = (hl.case(missing_false=True)
          .when(loc.in_autosome(), gt)
          .when((loc.in_y_par() | loc.in_y_nonpar()) & (mt.sex == "F"), hl.missing(hl.tcall))
          .when(~non_par, gt)
          .when((mt.sex == "M") & gt.is_het(), hl.missing(hl.tcall))
          .when(mt.sex == "M", hl.call(gt[0], phased=False))
          .default(gt))
    mt = mt.annotate_entries(GT=gt, depth=hl.or_else(mt.DP, mt.MIN_DP))
    mt = mt.filter_entries(((mt.depth >= a.min_dp) | hl.is_missing(mt.depth))
                           & ((mt.GQ >= a.min_gq) | hl.is_missing(mt.GQ)))

    mt = mt.annotate_rows(AC=hl.agg.sum(mt.GT.n_alt_alleles()),
                          AN=hl.agg.sum(mt.GT.ploidy),
                          HC=hl.agg.count_where(mt.GT.is_diploid() & mt.GT.is_hom_var()))
    ht = mt.rows().select("AC", "AN", "HC")
    ht = ht.filter(ht.AC > 0)
    ht = ht.annotate(AF=hl.if_else(ht.AN > 0, ht.AC / ht.AN, hl.missing(hl.tfloat64)),
                     variant_id=hl.delimit([ht.locus.contig.replace("^chr", ""), hl.str(ht.locus.position),
                                            ht.alleles[0], ht.alleles[1]], "-"))
    ht.key_by("variant_id").select("AC", "AN", "AF", "HC").export(a.out)


if __name__ == "__main__":
    main()
