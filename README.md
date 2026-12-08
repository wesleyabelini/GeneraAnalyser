# GeneraAnalyser — a local personal-genomics browser

**English** · [Português](README.pt-BR.md)

Visualize, annotate and study **genotyping-array** data (GRCh37/hg19) for a family: you, your father and your mother.
Everything runs **100% offline** on your own machine.

> **Not a medical device.** This is an educational and exploratory tool. Genotyping arrays have a high false-positive
> rate for rare variants (Weedon et al., *BMJ* 2021). Nothing here is a diagnosis: confirm any finding with a clinical
> test and a genetics professional.

## Privacy

- Genotypes **never leave your machine**. The server listens on `127.0.0.1` only, the frontend uses no CDN or telemetry,
  and the local LLM (Ollama) is only accepted on a loopback address (`backend/llm.py` refuses anything else).
- The internet is used exactly once, by `backend/download_refs.py`, to download **public** reference databases (ClinVar,
  RefSeq, cytoBand, PharmGKB). None of your data is sent anywhere.
- `gen/` (your files) and `data/` (the generated database) are git-ignored, as is any `.csv`, `.vcf` or `.db` file.
- `tools/check_privacy.py` blocks commits that contain genetic data, notebook outputs, personal paths or any term you list
  in `.privacy-terms`. It runs on GitHub Actions on every push; install it as a local hook too (see below).

## Features

| tab | what it shows |
|---|---|
| Overview | ideogram with each person's variants, call rate, inferred sex, chip |
| Neuro / early-onset Alzheimer's | audit of PSEN1, APP, PSEN2 and APOE: array coverage, blind spots, APOE haplotype |
| Pharmacogenomics | PharmGKB clinical annotations (levels 1A–2B) with each person's genotype text |
| Metabolism, Traits | marker panels (YAML) with evidence level and interpretation per allele copy number |
| Clinical genes | ACMG SF v3.3 (84 genes) and recessive carrier screening: coverage and status per person |
| ClinVar | every annotated variant, with search, filters and per-call QC |
| Inheritance | parent of origin for each allele, duo and trio QC, Mendelian errors |
| Chat | questions to a local LLM, with context built from your own database (local RAG) |
| Learn | step-by-step calculations, glossary, read-only SQL console and 16 exercises |

The interface is available in **English and Brazilian Portuguese**: use the PT/EN switch in the top bar (the choice is
remembered by the browser; the first visit follows the browser language). Panels, notes, step-by-step explanations,
exercises and LLM answers follow the selected language.

## Requirements

- Python 3.10+ (on Windows the `py` launcher; on Linux/macOS replace `py` with `python3`)
- Node.js 18+ (to build the frontend)
- Optional: [Ollama](https://ollama.com) with a model of up to ~8B parameters for the chat

## Your files

Put the genotyping CSVs in `gen/` with these names:

| file | who | required |
|---|---|---|
| `gen/me.csv` | you (the proband; "filho" in the UI) | yes |
| `gen/father.csv` | your father | at least one parent |
| `gen/mother.csv` | your mother | at least one parent |

Expected format (Genera export; GRCh37 coordinates):

```
RSID,CHROMOSOME,POSITION,RESULT
rs123,1,123456,AG          (fictitious row, only to show the format)
```

Affymetrix/Axiom (`Affx-…`) and Illumina (`ilmnseq_rs…`) probe IDs are normalized to rsIDs, and each person may have
been genotyped on a different chip. Other formats (23andMe, AncestryDNA, VCF) are not supported yet (see
[docs/ROADMAP.md](docs/ROADMAP.md), in Portuguese).

With only one parent (a duo), the origin of an allele can only be inferred by exclusion and many loci stay "ambiguous".
With a **trio**, the origin is resolved whenever at least one parent is homozygous, and QC adds the trio Mendelian error
rate, X and mitochondrial concordance with the mother, and *de novo* candidates (on an array, almost always a genotyping
error).

## Running

Windows, all in one:

```powershell
.\start.ps1      # downloads references, processes genomes and builds the frontend (only what is missing); opens http://127.0.0.1:8000
```

Step by step (any OS):

```powershell
py -m pip install -r backend\requirements.txt
py backend\download_refs.py        # ClinVar GRCh37, RefSeq hg19, cytoBand, PharmGKB (~210 MB, once)
py backend\process_genome.py       # builds data\genome.db (~1 min)
cd frontend; npm install; npm run build; cd ..
py -m uvicorn server:app --app-dir backend --host 127.0.0.1 --port 8000
```

Other paths: `py backend\process_genome.py --father X.csv --mother Y.csv --me Z.csv --db out.db`.
`start.ps1` reprocesses automatically when a CSV in `gen/` or a YAML panel is newer than the database.

LLM: `ollama pull <model>`; pick the model in the top bar or through the `LLM_MODEL` and `OLLAMA_URL` (loopback only)
environment variables.

Frontend with hot reload: `cd frontend; npm run dev` → http://127.0.0.1:5173 (proxies `/api` → :8000).

## Thematic panels (`panels/*.yaml`)

The Metabolism, Traits and Clinical genes tabs are generated from YAML files: a new panel is a new file, no code needed.

- `kind: markers`: SNPs with an effect allele (GRCh37 + strand), evidence level (`forte`/`moderada`/`fraca`, i.e.
  strong/moderate/weak) and a text for 0, 1 and 2 copies. Palindromic SNPs (A/T, C/G) are rejected unless the marker
  declares `palindrome_ok: true`.
- `kind: genes`: audited genes (array probes, covered ClinVar P/LP variants and a status per person), with each gene's
  reporting rule (dominant, recessive, homozygous only).
- Every text field takes an English translation in a sibling field with the `_en` suffix (`title_en`, `name_en`,
  `interp_en`, `condition_en`…). The validator lists any text still missing a translation.

```powershell
py backend\panel_defs.py      # validates the YAML files and prints a summary
```

## Learning track

The app doubles as bioinformatics study material:

- **How we got here**: in each variant's detail view, the calculation step by step (from the raw CSV line to dosage,
  inheritance and QC), with the source code of the pipeline function behind each step.
- **Glossary**: in study mode, underlined terms show a definition and an official source.
- **SQL console**: read-only queries on `genome.db`, with 16 auto-graded exercises.
- **Notebooks** (`notebooks/`): rebuild the panels with pandas.

```powershell
py -m pip install -r notebooks\requirements.txt
py -m jupyter lab notebooks
```

Notebook outputs show your genotypes. Clear them before committing
(`py -m jupyter nbconvert --clear-output --inplace notebooks\*.ipynb`); the privacy check blocks the commit if you forget.

## Contributing without leaking data

```powershell
py tools\check_privacy.py --install-hook   # once per clone: runs the check before every commit
copy .privacy-terms.example .privacy-terms # optional: names, e-mails and results that must never be committed
py tools\check_privacy.py                  # manual check of what is staged/tracked
```

Before your first push, check `git status`: `gen/`, `data/` and `CLAUDE.md` must not show up. Data that lands in a
commit stays in the history even after it is deleted.

## Layout

```
gen/                      me.csv + father.csv and/or mother.csv (inputs; git-ignored)
data/                     refs/ (downloaded public databases) and genome.db (generated SQLite); git-ignored
backend/
  download_refs.py        one-off download of the public references
  process_genome.py       pipeline: parser, ClinVar, EOAD audit, inheritance, PGx, panels, QC
  panels.py, panel_defs.py   EOAD/APOE coordinates; YAML panel loading and validation
  schema.sql              SQLite schema
  llm.py                  Ollama wrapper (streaming, prompts, loopback only)
  server.py               FastAPI API + local RAG + serves the frontend
  learn.py, exercises.py  learning track: step by step, SQL console, exercises
panels/                   YAML panels
notebooks/                teaching notebooks (committed without outputs)
tools/check_privacy.py    privacy check (local hook + GitHub Actions)
frontend/src/             React 18 + Vite + Tailwind 4 + TypeScript
docs/ROADMAP.md           roadmap (Portuguese)
```

## Database (`data/genome.db`)

| table | contents |
|---|---|
| `samples` | chip, call rate, inferred sex, statistics |
| `genotypes` | every raw genotype |
| `variants` | probes with relevant ClinVar annotation + EOAD genes; genotype, dosage and QC per person (`pai_*`, `mae_*`, `filho_*`; NULL for anyone not loaded) and allele origin |
| `variants_fts` | full-text search (gene, condition, consequence) |
| `pgx` | PharmGKB annotations with each person's genotype text |
| `panels`, `panel_markers`, `panel_genes` | YAML panels |
| `reports` | JSON for the EOAD audit and inheritance QC |
| `genes`, `cytobands` | RefSeq hg19 and bands for the ideogram |

Internally, people are identified as `pai` (father), `mae` (mother) and `filho` (child/proband) in columns and in the
API; the English names apply to input files and command-line options.

## Design decisions and caveats

- **Per-call QC** (`confiável` reliable / `confirmar` to confirm / `artefato provável` likely artifact): homozygous rare
  P/LP variants, rare indels (the array's `I`/`D` coding is inconsistent), heterozygous X calls outside the PAR in an XY
  individual, Mendelian inconsistencies and alleles outside REF/ALT are flagged as artifacts and hidden by default.
- **APOE** depends on rs429358 and rs7412, which not every array measures. When they are missing, the app shows what can
  be inferred from the parents.
- **Blind spots**: array coverage of genes such as PSEN1/APP/PSEN2 is minimal. To investigate familial early-onset
  Alzheimer's disease, the appropriate test is clinical sequencing, with genetic counseling.

## Data sources

ClinVar (NCBI), RefSeq and cytoBand (UCSC, hg19), PharmGKB/ClinPGx (CC BY-SA 4.0), ACMG SF v3.3 (Miller et al., *Genet Med*
2023). Each database has its own license; they are downloaded by the user and not redistributed here.

## License

[MIT](LICENSE).
