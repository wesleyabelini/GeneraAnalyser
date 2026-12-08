-- Schema do banco local data/genome.db (GRCh37/hg19)
-- Gerado por backend/process_genome.py. Nenhum dado sai da máquina.

PRAGMA journal_mode = WAL;

-- Metadados do processamento (datas e versões das referências)
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);

-- Amostras carregadas
CREATE TABLE samples (
    id         TEXT PRIMARY KEY,      -- 'pai' | 'mae' | 'filho' (só quem tem arquivo em gen/: father, mother, me)
    label      TEXT,
    file       TEXT,
    n_rows     INTEGER,
    n_called   INTEGER,
    n_nocall   INTEGER,
    call_rate  REAL,
    sex        TEXT,                  -- inferido por chamadas em Y / heterozigose em X
    chip       TEXT,
    stats_json TEXT
);

-- Genótipos brutos completos (consulta de qualquer rsID na UI)
CREATE TABLE genotypes (
    sample TEXT NOT NULL,
    probe  TEXT NOT NULL,             -- ID original do chip (rs…, Affx-…, ilmnseq_rs…)
    rsid   TEXT,                      -- rsID normalizado (NULL se a sonda não tem rsID)
    chrom  TEXT NOT NULL,
    pos    INTEGER NOT NULL,
    gt     TEXT NOT NULL              -- como veio no arquivo (AG, GA, --, II, DD, A…)
);
CREATE INDEX ix_gt_rsid ON genotypes(rsid);
CREATE INDEX ix_gt_pos  ON genotypes(chrom, pos);

-- Base leve: variantes do chip com anotação ClinVar relevante (ou em genes EOAD)
CREATE TABLE variants (
    id            INTEGER PRIMARY KEY,
    rsid          TEXT,
    chrom         TEXT NOT NULL,
    pos           INTEGER NOT NULL,
    ref           TEXT,
    alt           TEXT,
    gene          TEXT,
    genes         TEXT,
    clinvar_id    INTEGER,            -- VariationID (VCV)
    allele_id     INTEGER,
    clnsig        TEXT,               -- significado clínico (texto ClinVar)
    clnsigconf    TEXT,
    sig_class     TEXT,               -- pathogenic | likely_pathogenic | risk_factor | drug_response | ...
    sig_classes   TEXT,
    review_status TEXT,
    stars         INTEGER,            -- 0–4 (nível de revisão ClinVar)
    conditions    TEXT,
    consequence   TEXT,
    variant_type  TEXT,
    hgvs          TEXT,
    af_exac       REAL,
    af_tgp        REAL,
    rare          INTEGER,            -- 1 se AF < 1% (ou sem AF e P/LP)
    eoad_gene     TEXT,               -- PSEN1 | APP | PSEN2 | APOE | NULL
    pai_probe     TEXT, pai_gt   TEXT, pai_dosage   INTEGER, pai_zyg   TEXT, pai_note   TEXT,
    pai_qc        TEXT,               -- confiável | confirmar | artefato provável (só quando portador)
    mae_probe     TEXT, mae_gt   TEXT, mae_dosage   INTEGER, mae_zyg   TEXT, mae_note   TEXT,
    mae_qc        TEXT,               -- colunas da mãe ficam NULL se gen/mother.csv não existir
    filho_probe   TEXT, filho_gt TEXT, filho_dosage INTEGER, filho_zyg TEXT, filho_note TEXT,
    filho_qc      TEXT,
    inheritance   TEXT,               -- origem do alelo variante no filho (paterna, materna, ambígua…)
    qc_note       TEXT
);
CREATE INDEX ix_var_pos   ON variants(chrom, pos);
CREATE INDEX ix_var_rsid  ON variants(rsid);
CREATE INDEX ix_var_gene  ON variants(gene);
CREATE INDEX ix_var_class ON variants(sig_class);

-- Índice de busca textual (FTS5) sobre variants: use variants_fts MATCH '...'
CREATE VIRTUAL TABLE variants_fts USING fts5(
    rsid, gene, genes, conditions, clnsig, consequence,
    content='variants', content_rowid='id', tokenize='unicode61 remove_diacritics 2'
);

-- Genes RefSeq (hg19) para navegação regional
CREATE TABLE genes (symbol TEXT PRIMARY KEY, chrom TEXT, start INTEGER, end INTEGER, strand TEXT);
CREATE INDEX ix_genes_pos ON genes(chrom, start);

-- Bandas citogenéticas (ideograma)
CREATE TABLE cytobands (chrom TEXT, start INTEGER, end INTEGER, name TEXT, stain TEXT);

-- Farmacogenômica (PharmGKB/ClinPGx clinical annotations, nível 1A–3)
CREATE TABLE pgx (
    annotation_id INTEGER PRIMARY KEY,
    rsid TEXT, gene TEXT, level TEXT, score REAL, category TEXT,
    drugs TEXT, phenotypes TEXT, url TEXT,
    genotypes TEXT,                   -- JSON {genótipo: texto}
    pai_gt TEXT,   pai_text TEXT,   pai_note TEXT,
    mae_gt TEXT,   mae_text TEXT,   mae_note TEXT,
    filho_gt TEXT, filho_text TEXT, filho_note TEXT
);
CREATE INDEX ix_pgx_rsid ON pgx(rsid);

-- Painéis temáticos definidos em panels/*.yaml (um registro por arquivo)
CREATE TABLE panels (
    id TEXT PRIMARY KEY, kind TEXT,      -- kind: markers | genes
    ord INTEGER, tab TEXT, tab_label TEXT, icon TEXT, title TEXT, description TEXT, disclaimer TEXT,
    version TEXT, source_label TEXT, source_url TEXT, file TEXT, n_items INTEGER
);

-- Marcadores dos painéis kind=markers (metabolismo, características…): genótipo e interpretação por pessoa
CREATE TABLE panel_markers (
    panel TEXT, rsid TEXT, gene TEXT, category TEXT, name TEXT, trait TEXT,
    ref TEXT, effect TEXT,                -- alelos na fita +; dosage conta as cópias de 'effect'
    evidence TEXT,                        -- forte | moderada | fraca
    interp TEXT,                          -- JSON: textos para 0, 1 e 2 cópias
    source_label TEXT, source_url TEXT, allele_check TEXT,
    pai_gt TEXT,   pai_dosage INTEGER,   pai_text TEXT,   pai_note TEXT,
    mae_gt TEXT,   mae_dosage INTEGER,   mae_text TEXT,   mae_note TEXT,
    filho_gt TEXT, filho_dosage INTEGER, filho_text TEXT, filho_note TEXT,
    PRIMARY KEY (panel, rsid)
);

-- Genes dos painéis kind=genes (ACMG SF, portador): cobertura do chip e status por pessoa
CREATE TABLE panel_genes (
    panel TEXT, gene TEXT, refseq_symbol TEXT, category TEXT, condition TEXT,
    inheritance TEXT,                     -- AD | AR | SD | XL
    report TEXT,                          -- todas | bialelico | homozigoto:rsNNN (o que conta como achado)
    note TEXT, limitation TEXT,           -- regra especial e ponto cego conhecido do chip
    chrom TEXT, start INTEGER, end INTEGER, transcript TEXT,
    clinvar_plp INTEGER,                  -- variantes P/LP conhecidas no ClinVar (no gene inteiro)
    pai_probes INTEGER, pai_probes_cds INTEGER, pai_plp_covered INTEGER,
    pai_level TEXT,                       -- achado | portador | artefato | nada
    pai_status TEXT, pai_calls TEXT,      -- texto explicativo; JSON das chamadas P/LP com o alelo
    mae_probes INTEGER, mae_probes_cds INTEGER, mae_plp_covered INTEGER, mae_level TEXT, mae_status TEXT, mae_calls TEXT,
    filho_probes INTEGER, filho_probes_cds INTEGER, filho_plp_covered INTEGER, filho_level TEXT, filho_status TEXT, filho_calls TEXT,
    family_note TEXT,                     -- risco reprodutivo quando pai e mãe carregam variantes no mesmo gene
    PRIMARY KEY (panel, gene)
);

-- Atalho compatível com versões anteriores: o painel de metabolismo como tabela própria
CREATE VIEW metabolism AS
    SELECT rsid, gene, category, name, trait, ref, effect, evidence, interp, allele_check,
           pai_gt, pai_dosage, pai_text, pai_note, mae_gt, mae_dosage, mae_text, mae_note,
           filho_gt, filho_dosage, filho_text, filho_note
    FROM panel_markers WHERE panel = 'metab';

-- Relatórios consolidados em JSON (auditoria EOAD; QC de herança por dupla genitor→filho e do trio)
CREATE TABLE reports (name TEXT PRIMARY KEY, json TEXT);

-- Traduções dos textos gerados pelo pipeline (backend/i18n.py). As tabelas guardam o português;
-- com ?lang=en a API troca cada texto pelo inglês (busca exata). Valores-chave (QC, nível, evidência) não entram aqui.
CREATE TABLE i18n (pt TEXT PRIMARY KEY, en TEXT NOT NULL);
