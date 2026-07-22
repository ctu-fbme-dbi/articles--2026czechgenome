# CzechGenome GraphQL API — Reference

> Reference documentation for the CzechGenome GraphQL API.
>
> - **Endpoint:** `https://czechgenome.cz:45502/graphql`
> - **Source schema:** [`czechgenome.graphql`](./czechgenome.graphql) (introspected from the server)
> - **Root operations:** `query`, `mutation`

---

## Contents

- [Overview and authentication](#overview-and-authentication)
- [Enums](#enums)
- [Filter input types](#filter-input-types)
- [Queries](#queries)
  - [gene](#gene)
  - [region](#region)
  - [variant](#variant)
  - [transcript](#transcript)
  - [regionCount](#regioncount)
  - [searchSuggestions](#searchsuggestions)
  - [dataset](#dataset)
  - [datasetList](#datasetlist)
  - [database](#database)
  - [databaseList](#databaselist)
  - [variantDatabaseJobList](#variantdatabasejoblist)
  - [variantDatasetJobList](#variantdatasetjoblist)
  - [allowedAnnotatorsForDatabaseJob](#allowedannotatorsfordatabasejob)
  - [allowedReferenceGenomesForDatabaseJob](#allowedreferencegenomesfordatabasejob)
  - [filterOptions](#filteroptions)
  - [remainingSampleCount](#remainingsamplecount)
  - [remainingSamples](#remainingsamples)
- [Mutations](#mutations)
  - [submitNewDatabase](#submitnewdatabase)
  - [submitNewDataset](#submitnewdataset)
  - [cancelPendingJob](#cancelpendingjob)
  - [deleteDataset](#deletedataset)
  - [setDatasetPublic](#setdatasetpublic)
  - [setDatasetPrivate](#setdatasetprivate)
- [Hardening & Limits](#hardening--limits)

---

## Overview and authentication

The API exposes two root types: `Query` (reading data) and `Mutation` (creating databases/datasets and
managing them).

Access is controlled by three roles (managed via Azure / Entra ID groups):

| Role | Description |
|------|-------------|
| **Guest** | Unauthenticated visitor. May browse and query only datasets whose visibility is set to *Public*. Cannot see variant databases, private datasets, or jobs. |
| **User** | Authenticated user. No restrictions on reading data — sees all datasets and databases and manages jobs. |
| **Admin** | A user additionally granted the Admin role. Adds dataset management to the User role — deleting datasets and toggling public/private visibility. |

Each endpoint below lists an **Auth** field with the minimum required role.

---

## Enums

### `AnnotatorName`
Variant annotator used when creating a database.
- `nirvana`
- `vep`

> Note: currently only `nirvana` is supported as an option.

### `JobState`
Job state (database/dataset creation).
- `PENDING`
- `RUNNING`
- `COMPLETED`
- `FAILED`
- `CANCELLED`

### `PopulationSourceType`
Source of variant population frequencies.
- `frequencies_genome_allele_stats`
- `frequencies_exome_allele_stats`
- `frequencies_gnomad`
- `frequencies_gnomad_exom`
- `frequencies_oneKg`

### `ReferenceGenome`
Reference genome.
- `GRCh38`
- `GRCh37`

### `SourceType`
Variant data source type.
- `exome`
- `genome`

---

## Filter input types

Filters are used when creating a dataset (`submitNewDataset`) and when querying the count/list of
remaining samples (`remainingSampleCount`, `remainingSamples`).

### `DatasetFilterInput`
Root dataset filter.
```graphql
input DatasetFilterInput {
  sample_filter: SampleFilterInput   # sample filtering (phenotype)
  variant_filter: VariantFilterInput # variant and per-sample call filtering
}
```

### `SampleFilterInput`
```graphql
input SampleFilterInput {
  pheno_filter: FilterInput
}
```

### `VariantFilterInput`
```graphql
input VariantFilterInput {
  variant_format_filter: FilterInput       # per-sample FORMAT fields (e.g. DP, GQ)
  variant_info_filter: FilterInput          # variant INFO fields
  variant_frequencies_filter: FilterInput   # frequency filters
}
```

### `FilterInput`
A set of three filter kinds; each field is required (may be an empty list `[]`).
```graphql
input FilterInput {
  string_filters: [StringFilterInput!]!
  num_filters: [NumFilterInput!]!
  bool_filters: [BoolFilterInput!]!
}
```

### `StringFilterInput`
```graphql
input StringFilterInput {
  name: String!            # field name
  values: [String!]!       # allowed values
}
```

### `NumFilterInput`
```graphql
input NumFilterInput {
  name: String!
  greater_or_equal_than: Float   # lower bound (optional)
  lower_or_equal_than: Float     # upper bound (optional)
}
```

### `BoolFilterInput`
```graphql
input BoolFilterInput {
  name: String!
  value: Boolean!
}
```

---

## Queries

### gene

Returns a gene by its Ensembl ID or gene symbol within a given dataset (including variants, the
canonical transcript, coverage, and the list of transcripts).

- **Parameters:**
  - `gene_id` (String, optional): Ensembl gene ID (e.g. `ENSG00000155034`).
  - `gene_symbol` (String, optional): gene symbol (e.g. `FBXL18`). Provide `gene_id` **or** `gene_symbol`.
  - `dataset_id` (String, **required**): dataset the gene is retrieved from.
- **Returns:** a `Gene` object.
- **Auth:** guest/user (guest only for public datasets).

```graphql
query {
  gene(gene_symbol: "FBXL18", dataset_id: "1751893603806432274") {
    gene_id
    gene_symbol
    name
    chrom
    start
    stop
    canonical_transcript_id
    transcript_ids
    coverage_genome { pos mean }
    coverage_exome { pos mean }
    variants {
      variant_id
      chrom
      pos
      ref
      alt
      transcript_consequence_major { consequence gene_symbol }
      rsids
      clinical_significance
    }
  }
}
```

---

### region

Returns a genomic region (interval) — the genes, their symbols, coverage, and variants in the range.

- **Parameters:**
  - `chrom` (String, **required**): chromosome (e.g. `chr7`).
  - `start` (Int, **required**): start position.
  - `stop` (Int, **required**): end position.
  - `dataset_id` (String, **required**): dataset the region is retrieved from.
- **Returns:** a `Region` object.
- **Auth:** guest/user (guest only for public datasets).

```graphql
query {
  region(chrom: "chr7", start: 5500000, stop: 5600000, dataset_id: "1751893603806432274") {
    chrom
    start
    stop
    gene_ids
    gene_symbols
    coverage_genome { pos mean }
    coverage_exome { pos mean }
    variants {
      variant_id
      pos
      ref
      alt
      rsids
    }
  }
}
```

---

### variant

Returns detailed information about a specific variant by its ID.

- **Parameters:**
  - `variant_id` (String, **required**): unique variant identifier (e.g. `7-5500038-T-G`).
  - `dataset_id` (String, **required**): dataset the variant is retrieved from.
- **Returns:** a `VariantDetails` object.
- **Auth:** guest/user (guest only for public datasets).

```graphql
query {
  variant(variant_id: "7-5500038-T-G", dataset_id: "1751893603806432274") {
    variant_id
    chrom
    pos
    ref
    alt
    length
    source
    transcript_consequence_major {
      transcript_id
      gene_id
      gene_symbol
      consequence
      is_canonical
      hgvsp
      hgvsc
    }
    transcript_consequence {
      transcript_id
      gene_symbol
      consequence
      is_canonical
      hgvsc
    }
    rsids
    coverage_genome { pos mean }
    coverage_exome { pos mean }
    population_frequencies {
      source
      population_source
      populations {
        population_subtype
        allele_stats {
          allele_count
          allele_number
          homozygote_count
          allele_frequency
        }
      }
    }
    age_distribution_exome { bin_edges bin_freq }
    age_distribution_genome { bin_edges bin_freq }
    clinical_significance
    gene_ids
    gene_symbols
  }
}
```

---

### transcript

Returns a transcript by its ID — coordinates, gene, and variants on the transcript.

- **Parameters:**
  - `transcript_id` (String, **required**): transcript ID (e.g. `ENST00000382368.7`).
  - `dataset_id` (String, **required**): dataset the transcript is retrieved from.
- **Returns:** a `Transcript` object.
- **Auth:** guest/user (guest only for public datasets).

```graphql
query {
  transcript(transcript_id: "ENST00000382368.7", dataset_id: "1751893603806432274") {
    transcript_id
    chrom
    start
    stop
    gene_id
    gene_symbol
    coverage_genome { pos mean }
    coverage_exome { pos mean }
    variants {
      variant_id
      pos
      ref
      alt
      rsids
    }
  }
}
```

---

### regionCount

Returns the number of variants in a given region (a fast query that does not load the variants themselves).

- **Parameters:**
  - `chrom` (String, **required**): chromosome.
  - `start` (Int, **required**): start position.
  - `stop` (Int, **required**): end position.
  - `dataset_id` (String, **required**): dataset.
- **Returns:** `Int`.
- **Auth:** guest/user (guest only for public datasets).

```graphql
query {
  regionCount(chrom: "chr7", start: 5500000, stop: 5600000, dataset_id: "1751893603806432274")
}
```

---

### searchSuggestions

Returns suggestions for the search autocomplete — matching variant IDs, gene IDs, gene symbols, and
transcript IDs.

- **Parameters:**
  - `query` (String, **required**): the search string (leading letters/digits).
  - `dataset_id` (String, **required**): dataset to search in.
- **Returns:** a `SearchSuggestions` object.
- **Auth:** guest/user (guest only for public datasets).

```graphql
query {
  searchSuggestions(query: "FBXL", dataset_id: "1751893603806432274") {
    variant_ids
    gene_ids
    gene_symbols
    transcript_ids
  }
}
```

---

### dataset

Returns metadata for a single dataset.

- **Parameters:**
  - `dataset_id` (String, optional): dataset ID.
- **Returns:** a `DatasetInfo` object.
- **Auth:** guest/user (guest only for public datasets).

```graphql
query {
  dataset(dataset_id: "1751893603806432274") {
    dataset_id
    parent_database_id
    dataset_name
    version
    description
    reference_genome
    gene_count
    variant_count
    transcript_count
    created_date
    num_of_samples
    num_of_samples_xx
    num_of_samples_xy
    public
    filter_applied {
      sample_filter { pheno_filter { string_filters { name values } } }
      variant_filter { variant_format_filter { num_filters { name greater_or_equal_than } } }
    }
  }
}
```

---

### datasetList

Returns a list of datasets. For the guest role it contains only public datasets.

- **Parameters:** none.
- **Returns:** a list `[DatasetInfo!]!`.
- **Auth:** guest/user (guest sees only public datasets).

```graphql
query {
  datasetList {
    dataset_id
    parent_database_id
    dataset_name
    version
    reference_genome
    num_of_samples
    variant_count
    public
  }
}
```

---

### database

Returns metadata for a single variant database, including the available filter options.

- **Parameters:**
  - `database_id` (String, **required**): database ID.
- **Returns:** a `DatabaseInfo` object.
- **Auth:** user (databases are not visible to the guest role).

```graphql
query {
  database(database_id: "1750963050105451620") {
    database_id
    database_name
    version
    description
    reference_genome
    created_date
    num_of_samples
    variant_count
    public
    filter_options {
      pheno_filter_options {
        string_filters { name distinct_values fraction_non_missing }
        num_filters { name min_value max_value fraction_non_missing }
        bool_filters { name fraction_non_missing }
      }
    }
  }
}
```

---

### databaseList

Returns a list of all variant databases.

- **Parameters:** none.
- **Returns:** a list `[DatabaseInfo!]!`.
- **Auth:** user.

```graphql
query {
  databaseList {
    database_id
    database_name
    version
    reference_genome
    num_of_samples
    variant_count
    public
  }
}
```

---

### variantDatabaseJobList

Returns a list of all submitted variant database creation jobs.

- **Parameters:** none.
- **Returns:** a list `[VariantDatabaseJob!]!`.
- **Auth:** user.

```graphql
query {
  variantDatabaseJobList {
    id
    database_id
    database_name
    database_description
    state
    submitted_date
    start_date
    end_date
  }
}
```

---

### variantDatasetJobList

Returns a list of all submitted dataset creation jobs (including the applied filter).

- **Parameters:** none.
- **Returns:** a list `[VariantDatasetJob!]!`.
- **Auth:** user.

```graphql
query {
  variantDatasetJobList {
    id
    parent_database_id
    dataset_id
    dataset_name
    dataset_description
    state
    num_of_samples
    submitted_date
    start_date
    end_date
    filter_applied {
      sample_filter {
        pheno_filter {
          string_filters { name values }
          num_filters { name greater_or_equal_than lower_or_equal_than }
          bool_filters { name value }
        }
      }
      variant_filter {
        variant_format_filter {
          num_filters { name greater_or_equal_than lower_or_equal_than }
        }
      }
    }
  }
}
```

---

### allowedAnnotatorsForDatabaseJob

Returns a list of valid annotator names that can be chosen when creating a new database. The values are
defined in the backend application's configuration.

- **Parameters:** none.
- **Returns:** a list `[AnnotatorName]`.
- **Auth:** user.

```graphql
query {
  allowedAnnotatorsForDatabaseJob
}
```

---

### allowedReferenceGenomesForDatabaseJob

Returns a list of valid reference genomes that can be chosen when creating a new database. The values are
defined in the backend application's configuration.

- **Parameters:** none.
- **Returns:** a list `[ReferenceGenome]`.
- **Auth:** user.

```graphql
query {
  allowedReferenceGenomesForDatabaseJob
}
```

---

### filterOptions

Returns the available filter options for a given database (phenotype, FORMAT, INFO, and frequency). Used
to build the filter for `submitNewDataset`.

- **Parameters:**
  - `database_id` (String, **required**): database ID.
- **Returns:** a `DatasetFilterOptions` object (non-null).
- **Auth:** user.

```graphql
query {
  filterOptions(database_id: "1750963050105451620") {
    pheno_filter_options {
      string_filters { name distinct_values fraction_non_missing }
      num_filters { name min_value max_value fraction_non_missing }
      bool_filters { name fraction_non_missing }
    }
    variant_format_filter_options { string_filters num_filters bool_filters }
    variant_info_filter_options {
      string_filters { name distinct_values fraction_non_missing }
      num_filters { name min_value max_value fraction_non_missing }
      bool_filters { name fraction_non_missing }
    }
    variant_frequencies_filter_options { string_filters num_filters bool_filters }
  }
}
```

---

### remainingSampleCount

Returns the number of samples that would remain in the database after applying the given filter. Useful
for a preview before creating a dataset.

- **Parameters:**
  - `database_id` (String, **required**): database ID.
  - `filter` (DatasetFilterInput, **required**): the filter to apply.
- **Returns:** `Int!`.
- **Auth:** user.

```graphql
query {
  remainingSampleCount(
    database_id: "1750963050105451620"
    filter: {
      sample_filter: {
        pheno_filter: {
          string_filters: []
          num_filters: []
          bool_filters: [{ name: "smoker", value: true }]
        }
      }
      variant_filter: {
        variant_format_filter: {
          string_filters: []
          num_filters: [{ name: "DP", greater_or_equal_than: 20 }]
          bool_filters: []
        }
        variant_info_filter: { string_filters: [], num_filters: [], bool_filters: [] }
        variant_frequencies_filter: { string_filters: [], num_filters: [], bool_filters: [] }
      }
    }
  )
}
```

---

### remainingSamples

Returns the list of sample IDs that would remain in the database after applying the given filter.

- **Parameters:**
  - `database_id` (String, **required**): database ID.
  - `filter` (DatasetFilterInput, **required**): the filter to apply.
- **Returns:** a list `[String]!`.
- **Auth:** user.

```graphql
query {
  remainingSamples(
    database_id: "1750963050105451620"
    filter: {
      sample_filter: {
        pheno_filter: { string_filters: [], num_filters: [], bool_filters: [] }
      }
      variant_filter: {
        variant_format_filter: {
          string_filters: []
          num_filters: [{ name: "GQ", greater_or_equal_than: 20 }]
          bool_filters: []
        }
        variant_info_filter: { string_filters: [], num_filters: [], bool_filters: [] }
        variant_frequencies_filter: { string_filters: [], num_filters: [], bool_filters: [] }
      }
    }
  )
}
```

---

## Mutations

### submitNewDatabase

Submits a job to create a new variant database from the provided arguments.

- **Parameters:**
  - `donors_info_csv_path` (String, **required**): path to the donors info CSV file.
  - `gvcf_folder_path` (String, **required**): path to the folder with gVCF and tabix files.
  - `gvcf_file_extension` (String, **required**): extension of the gVCF files to look for (e.g. `g.vcf.gz`).
  - `ref_genome` (String, **required**): reference genome used (e.g. `GRCh38`).
  - `description` (String, **required**): string description of the database.
  - `name` (String, **required**): string name of the database.
  - `database_version` (String, **required**): string version of the database.
  - `male_str` (String, **required**): string representing the male sex in the `sex` column of the CSV (e.g. `M`).
  - `female_str` (String, **required**): string representing the female sex in the `sex` column of the CSV (e.g. `F`).
  - `genome_str` (String, **required**): string representing the *genome* type in the `type` column of the CSV (e.g. `g`).
  - `exome_str` (String, **required**): string representing the *exome* type in the `type` column of the CSV (e.g. `e`).
  - `excluded_pheno_filter_fields` ([String!]!, **required**): list of CSV column names that should not be used as phenotype filter options.
  - `annotator_name` (String, **required**): name of the variant annotator to use (e.g. `nirvana`, `vep`) — currently only `nirvana` is supported.
- **Returns:** `Boolean` — `true` if the submission was successful.
- **Auth:** user.

```graphql
mutation {
  submitNewDatabase(
    donors_info_csv_path: "input/gvcf/info.csv"
    gvcf_folder_path: "input/gvcf"
    gvcf_file_extension: "g.vcf.gz"
    ref_genome: "GRCh38"
    description: "Testing database for 2 samples"
    name: "Testing database for 2 samples."
    database_version: "0.0"
    male_str: "M"
    female_str: "F"
    genome_str: "g"
    exome_str: "e"
    excluded_pheno_filter_fields: ["sample_id", "patient_id"]
    annotator_name: "nirvana"
  )
}
```

---

### submitNewDataset

Submits a job to create a new dataset from the given database according to the specified filter.

- **Parameters:**
  - `parent_database_id` (String, **required**): ID of the database the dataset is created from.
  - `dataset_name` (String, **required**): string name of the dataset.
  - `description` (String, **required**): string description of the dataset.
  - `dataset_filter` (DatasetFilterInput, **required**): the filter applied to the database.
  - `dataset_version` (String, **required**): string version of the dataset.
- **Returns:** `Boolean` — `true` if the submission was successful.
- **Auth:** user.

```graphql
mutation {
  submitNewDataset(
    parent_database_id: "1750963050105451620"
    dataset_name: "2 samples 1000genome"
    description: "All 2 samples 1000genome, DP > 20, GQ > 20"
    dataset_version: "0.0"
    dataset_filter: {
      sample_filter: {
        pheno_filter: { string_filters: [], num_filters: [], bool_filters: [] }
      }
      variant_filter: {
        variant_format_filter: {
          string_filters: []
          num_filters: [
            { name: "DP", greater_or_equal_than: 20 }
            { name: "GQ", greater_or_equal_than: 20 }
          ]
          bool_filters: []
        }
        variant_info_filter: { string_filters: [], num_filters: [], bool_filters: [] }
        variant_frequencies_filter: { string_filters: [], num_filters: [], bool_filters: [] }
      }
    }
  )
}
```

---

### cancelPendingJob

If the job is still in the `PENDING` state, sets its state to `CANCELLED`.

- **Parameters:**
  - `job_id` (String, **required**): ID of the job to cancel.
- **Returns:** `Boolean` — `true` if the request was successful.
- **Auth:** user.

```graphql
mutation {
  cancelPendingJob(job_id: "1751893603806490480")
}
```

---

### deleteDataset

Deletes a variant dataset — the dataset data is actually removed from the variant data storage.

- **Parameters:**
  - `dataset_id` (String, **required**): ID of the variant dataset to delete.
- **Returns:** `Boolean` — `true` if the request was successful.
- **Auth:** user + admin.

```graphql
mutation {
  deleteDataset(dataset_id: "1751893603806432274")
}
```

---

### setDatasetPublic

Sets the variant dataset's `public` attribute to `true`. If the dataset is already public, no error is raised.

- **Parameters:**
  - `dataset_id` (String, **required**): ID of the variant dataset to set as public.
- **Returns:** a `DatasetInfo` object — the updated dataset metadata.
- **Auth:** user + admin.

```graphql
mutation {
  setDatasetPublic(dataset_id: "1751893603806432274") {
    dataset_id
    dataset_name
    public
  }
}
```

---

### setDatasetPrivate

Sets the variant dataset's `public` attribute to `false`. If the dataset is already private, no error is raised.

- **Parameters:**
  - `dataset_id` (String, **required**): ID of the variant dataset to set as private.
- **Returns:** a `DatasetInfo` object — the updated dataset metadata.
- **Auth:** user + admin.

```graphql
mutation {
  setDatasetPrivate(dataset_id: "1751893603806432274") {
    dataset_id
    dataset_name
    public
  }
}
```

---

## Hardening & Limits

The following cross-cutting protection applies to every query and mutation. It is controlled by the
`graphql.max_root_fields` configuration value in the backend, not by the schema.

- **Root-field breadth limit** — a single operation is capped at `graphql.max_root_fields` effective root
  fields (aliases are counted individually; fragment/inline-fragment spreads are expanded before
  counting; default `15`). Operations over the limit are rejected at validation time with a
  `GraphQLError`, before any resolver runs — this guards against a single authenticated request aliasing
  the same expensive resolver hundreds of times.
