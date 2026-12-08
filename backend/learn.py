"""
learn.py — Trilha de aprendizado: endpoints didáticos sobre o data/genome.db.

  /api/learn/trace/variant/{id}   passo a passo de como cada valor da variante foi calculado
  /api/learn/trace/apoe           passo a passo do haplótipo APOE
  /api/learn/schema               tabelas e colunas do banco
  /api/learn/sql                  console SQL somente leitura
  /api/learn/exercises            exercícios de SQL com correção automática
  /api/learn/notebooks            notebooks Jupyter disponíveis em notebooks/

O passo a passo reexecuta as MESMAS funções do pipeline (process_genome.py) e mostra o código-fonte
delas, para o estudante ver exatamente o que foi feito. Nada sai da máquina.
"""
from __future__ import annotations

import inspect
import json
import re
import sqlite3
import time
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

import process_genome as pg
from exercises import EXERCISES
from i18n import en_of, tjoin, tr
from panels import APOE_HAPLOTYPES, APOE_SNPS

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "genome.db"
NB_DIR = ROOT / "notebooks"
LABEL = pg.LABELS
LABEL_EN = getattr(pg, "LABELS_EN", {"pai": "Father", "mae": "Mother", "filho": "Child"})
# Zigosidade é valor de dados (coluna *_zyg); o inglês só aparece dentro dos textos explicativos.
ZYG_EN = {"referência": "reference", "heterozigoto": "heterozygous", "homozigoto": "homozygous",
          "hemizigoto": "hemizygous"}

router = APIRouter(prefix="/api/learn")


def db() -> sqlite3.Connection:
    if not DB_PATH.exists():
        raise HTTPException(503, tr("Banco não encontrado. Rode: py backend/process_genome.py",
                                    "Database not found. Run: py backend/process_genome.py"))
    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True, check_same_thread=False)
    con.row_factory = sqlite3.Row
    return con


# ---------------------------------------------------------------------------
# Código-fonte das funções do pipeline (mostrado na UI)
# ---------------------------------------------------------------------------
FUNCS = {
    "norm_rsid": pg.norm_rsid, "Sample.lookup": pg.Sample.lookup, "gt_kind": pg.gt_kind, "norm_gt": pg.norm_gt,
    "allele_kind": pg.allele_kind, "dosage": pg.dosage, "zygosity": pg.zygosity, "transmission": pg.transmission, "can_transmit": pg.can_transmit,
    "qc_rules": pg.qc_rules, "qc_level": pg.qc_level, "apoe_genotype": pg.apoe_genotype,
    "marker_call": pg.marker_call, "allele_check": pg.allele_check, "gene_status": pg.gene_status,
    "family_note": pg.family_note,
}


def source(name: str) -> dict:
    lines, start = inspect.getsourcelines(FUNCS[name])
    return {"name": name, "file": "backend/process_genome.py", "line": start, "source": "".join(lines)}


@router.get("/code/{name}")
def code(name: str):
    """Código-fonte de uma função do pipeline (lista em FUNCS)."""
    if name not in FUNCS:
        raise HTTPException(404, tr(f"Função '{name}' não está na lista didática",
                                    f"Function '{name}' is not in the teaching list"))
    return source(name)


def step(title: str, text: str, data: list | None = None, code: str | None = None, status: str = "ok") -> dict:
    """status: ok | warn | stop (o cálculo para aqui) | info"""
    return {"title": title, "text": text, "data": data or [], "code": code, "status": status}


# ---------------------------------------------------------------------------
# Passo a passo de uma variante
# ---------------------------------------------------------------------------
def sample_sex(con) -> dict:
    return {r["id"]: r["sex"] for r in con.execute("SELECT id, sex FROM samples")}


def present(con) -> list[str]:
    """Amostras do banco na ordem pai, mãe, filho."""
    have = {r[0] for r in con.execute("SELECT id FROM samples")}
    return [s for s in pg.FAMILY if s in have]


def trace_sample(con, v: dict, s: str, sex: str, kind: str) -> dict:
    steps: list[dict] = []
    raw = [dict(r) for r in con.execute(
        "SELECT probe, rsid, chrom, pos, gt FROM genotypes WHERE sample=? AND (rsid=? OR (chrom=? AND pos=?))",
        (s, v["rsid"], v["chrom"], v["pos"]))]
    chosen_probe, stored_gt = v.get(f"{s}_probe"), v.get(f"{s}_gt")
    who, who_en = LABEL[s], LABEL_EN.get(s, s)

    # 1. linhas brutas
    if not raw:
        steps.append(step(
            tr("Linha no arquivo bruto", "Line in the raw file"),
            tr(f"Nenhuma sonda do chip de {who} tem o {v['rsid'] or 'rsID'} nem a posição chr{v['chrom']}:{v['pos']}. "
               "Um microarranjo só mede as posições que foram desenhadas no chip, então este locus não foi medido.",
               f"No probe on the {who_en}'s chip has {v['rsid'] or 'the rsID'} or position chr{v['chrom']}:{v['pos']}. "
               "A genotyping array (microarray) only measures the positions designed into the chip, so this locus "
               "was not measured."),
            status="stop"))
        return {"sample": s, "steps": steps}
    lines = [{"label": "RSID,CHROMOSOME,POSITION,RESULT", "value": f"{r['probe']},{r['chrom']},{r['pos']},{r['gt']}",
              "highlight": r["probe"] == chosen_probe and r["gt"] == stored_gt} for r in raw]
    steps.append(step(
        tr("Linha no arquivo bruto", "Line in the raw file"),
        tr("O arquivo da Genera tem uma linha por sonda do chip: o identificador da sonda, o cromossomo, a posição "
           "(GRCh37) e o genótipo medido. Estas são as linhas que batem com a variante (em destaque a usada).",
           "The Genera file has one line per chip probe: the probe identifier, the chromosome, the position "
           "(GRCh37) and the measured genotype. These are the lines that match the variant (the one used is highlighted)."),
        lines))

    # 2. seleção da sonda
    sel = next((r for r in raw if r["probe"] == chosen_probe and r["gt"] == stored_gt), raw[0])
    by_rsid = sel["rsid"] == v["rsid"] and v["rsid"] is not None
    norm = pg.norm_rsid(sel["probe"])
    renamed = sel["probe"] != norm and norm
    steps.append(step(
        tr("Seleção da sonda", "Probe selection"),
        tr(("A sonda foi encontrada pelo rsID. " if by_rsid else "A sonda foi encontrada pela posição (o rsID não bateu). ")
           + (f"O ID original '{sel['probe']}' foi normalizado para '{norm}' com a expressão regular (rs\\d+)$, "
              "porque cada fabricante de chip escreve o ID de um jeito." if renamed else "")
           + (f" Havia {len(raw)} candidatas; a função prefere uma sonda do mesmo tipo da variante ({kind})." if len(raw) > 1 else ""),
           ("The probe was found by rsID. " if by_rsid else "The probe was found by position (the rsID did not match). ")
           + (f"The original ID '{sel['probe']}' was normalized to '{norm}' with the regular expression (rs\\d+)$, "
              "because each chip manufacturer writes the ID in its own way." if renamed else "")
           + (f" There were {len(raw)} candidates; the function prefers a probe of the same type as the variant ({kind})."
              if len(raw) > 1 else "")),
        [{"label": tr("sonda", "probe"), "value": sel["probe"]},
         {"label": tr("rsID normalizado", "normalized rsID"), "value": norm or "—"},
         {"label": tr("busca", "lookup"), "value": tr("por rsID", "by rsID") if by_rsid else tr("por posição", "by position")}],
        code="Sample.lookup"))

    gt = sel["gt"]
    # 3. tipo
    k = pg.gt_kind(gt)
    kind_txt = {"nocall": ("sem chamada: o equipamento não conseguiu decidir o genótipo",
                           "no call: the instrument could not decide the genotype"),
                "snv": ("SNV: letras A/C/G/T", "SNV: letters A/C/G/T"),
                "indel": ("indel: o chip usa I (inserção) e D (deleção)", "indel: the chip uses I (insertion) and D (deletion)"),
                "other": ("formato desconhecido", "unknown format")}[k]
    steps.append(step(tr("Tipo de chamada", "Call type"), tr(f"'{gt}' → {kind_txt[0]}.", f"'{gt}' → {kind_txt[1]}."),
                      [{"label": "gt_kind", "value": k}],
                      code="gt_kind", status="stop" if k == "nocall" else "ok"))
    if k == "nocall":
        return {"sample": s, "steps": steps}

    # 4. normalização
    ng = pg.norm_gt(gt)
    steps.append(step(
        tr("Normalização do genótipo", "Genotype normalization"),
        tr("Um genótipo não tem ordem (GA e AG são a mesma coisa), então os alelos são ordenados para comparar. "
           + ("Uma letra só significa hemizigoto: uma única cópia do cromossomo (X ou Y em homens, MT)." if len(gt) == 1 else ""),
           "A genotype has no order (GA and AG are the same thing), so the alleles are sorted before comparing. "
           + ("A single letter means hemizygous: only one copy of the chromosome (X or Y in males, MT)." if len(gt) == 1 else "")),
        [{"label": tr("bruto", "raw"), "value": gt}, {"label": tr("normalizado", "normalized"), "value": ng}], code="norm_gt"))

    # 5. REF/ALT
    ref, alt = v["ref"], v["alt"]
    ak = pg.allele_kind(ref, alt)
    pal = ak == "snv" and {ref, alt} in ({"A", "T"}, {"C", "G"})
    steps.append(step(
        tr("Alelos de referência (ClinVar)", "Reference alleles (ClinVar)"),
        tr(f"O ClinVar descreve a variante na fita + do genoma: REF é a base do genoma de referência e ALT é a "
           f"base alterada. Tipo: {ak}."
           + (" Atenção: este SNP é palindrômico (A/T ou C/G). O complemento de A é T e de C é G, então não dá para "
              "saber pela letra se o chip leu a fita + ou a fita −. O pipeline assume a fita +." if pal else ""),
           f"ClinVar describes the variant on the + strand of the genome: REF is the base in the reference genome and ALT "
           f"is the changed base. Type: {ak}."
           + (" Caution: this SNP is palindromic (A/T or C/G). The complement of A is T and of C is G, so the letter alone "
              "cannot tell whether the chip read the + strand or the − strand. The pipeline assumes the + strand." if pal else "")),
        [{"label": "REF", "value": ref}, {"label": "ALT", "value": alt}, {"label": tr("tipo", "type"), "value": ak}],
        code="allele_kind", status="warn" if pal else "ok"))

    # 6. fita
    d, note = pg.dosage(gt, ref, alt)
    if ak == "snv" and k == "snv":
        comp = gt.translate(pg.COMP)
        if set(gt) <= {ref, alt}:
            txt = tr(f"As letras de '{gt}' estão em {{{ref}, {alt}}}: o chip leu a mesma fita do ClinVar.",
                     f"The letters of '{gt}' are in {{{ref}, {alt}}}: the chip read the same strand as ClinVar.")
            st = "ok"
            data = [{"label": tr("letras", "letters"), "value": "".join(sorted(set(gt)))}, {"label": "REF/ALT", "value": f"{ref}/{alt}"}]
        elif set(comp) <= {ref, alt}:
            txt = tr(f"As letras de '{gt}' não estão em {{{ref}, {alt}}}, mas o complemento ('{comp}': A↔T, C↔G) está. "
                     "O chip leu a fita oposta, então o genótipo é complementado antes de contar.",
                     f"The letters of '{gt}' are not in {{{ref}, {alt}}}, but the complement ('{comp}': A↔T, C↔G) is. "
                     "The chip read the opposite strand, so the genotype is complemented before counting.")
            st = "warn"
            data = [{"label": tr("bruto", "raw"), "value": gt}, {"label": tr("complemento", "complement"), "value": comp}]
        else:
            txt = tr(f"Nem '{gt}' nem o complemento '{comp}' cabem em {{{ref}, {alt}}}. O alelo medido não é o "
                     "descrito pelo ClinVar (outro alelo no mesmo locus ou erro de sonda).",
                     f"Neither '{gt}' nor its complement '{comp}' fits in {{{ref}, {alt}}}. The measured allele is not the "
                     "one described by ClinVar (another allele at the same locus, or a probe error).")
            st = "warn"
            data = [{"label": tr("bruto", "raw"), "value": gt}, {"label": tr("complemento", "complement"), "value": comp}]
        steps.append(step(tr("Comparação com REF/ALT e fita", "Comparison with REF/ALT and strand"), txt, data,
                          code="dosage", status=st))
    elif ak in ("deletion", "insertion"):
        is_del = ak == "deletion"
        steps.append(step(
            tr("Indel no chip", "Indel on the chip"),
            tr(f"Para indels o chip não escreve as bases: usa I (inserção) e D (deleção). Esta variante é uma "
               f"{'deleção' if is_del else 'inserção'}, então o alelo ALT é '{'D' if is_del else 'I'}'.",
               f"For indels the chip does not write the bases: it uses I (insertion) and D (deletion). This variant is a "
               f"{'deletion' if is_del else 'insertion'}, so the ALT allele is '{'D' if is_del else 'I'}'."),
            [{"label": tr("genótipo", "genotype"), "value": gt}], code="dosage", status="ok" if k == "indel" else "stop"))

    # 7. dosagem
    if d is None:
        steps.append(step(tr("Dosagem do ALT", "ALT dosage"),
                          tr(f"Não calculada: {note}.", f"Not calculated: {en_of(note)}."), code="dosage", status="stop"))
    else:
        steps.append(step(
            tr("Dosagem do ALT", "ALT dosage"),
            tr("A dosagem é o número de cópias do alelo ALT (0, 1 ou 2). É o número usado em todas as análises seguintes.",
               "The dosage is the number of copies of the ALT allele (0, 1 or 2). It is the number used in all the "
               "following analyses."),
            [{"label": tr("dosagem", "dosage"), "value": str(d)}]
            + ([{"label": tr("nota", "note"), "value": note}] if note else []), code="dosage"))
        z = pg.zygosity(gt, d, v["chrom"], sex)
        sex_chr = v["chrom"] in ("X", "Y", "MT")
        xy = "XY" if sex == "M" else "XX"
        steps.append(step(
            tr("Zigosidade", "Zygosity"),
            tr(f"Com dosagem {d}" + (f" num indivíduo {xy}" if sex_chr else "")
               + f": {z}. Heterozigoto = uma cópia de cada alelo; homozigoto = duas cópias iguais; hemizigoto = só existe "
                 "uma cópia do cromossomo.",
               f"With dosage {d}" + (f" in an {xy} individual" if sex_chr else "")
               + f": {z} ({ZYG_EN.get(z, z)}). Heterozygous = one copy of each allele; homozygous = two identical copies; "
                 "hemizygous = there is only one copy of the chromosome."),
            [{"label": tr("zigosidade", "zygosity"), "value": z or "—"}], code="zygosity"))

    # conferência com o banco
    if d != v.get(f"{s}_dosage"):
        steps.append(step(tr("Conferência", "Cross-check"),
                          tr(f"O valor recalculado ({d}) difere do banco ({v.get(f'{s}_dosage')}). "
                             "Reprocesse com py backend/process_genome.py.",
                             f"The recalculated value ({d}) differs from the database ({v.get(f'{s}_dosage')}). "
                             "Reprocess with py backend/process_genome.py."), status="warn"))

    # 8. QC
    if d:
        rules = pg.qc_rules(v, s, sex, kind)
        level, _ = pg.qc_level(rules)
        steps.append(step(
            tr("Controle de qualidade da chamada", "Call quality control"),
            tr("Microarranjos erram muito em variantes raras (Weedon et al., BMJ 2021). Cada regra abaixo é testada; "
               "regras de artefato vencem, e uma variante P/LP rara sem outro problema fica como 'confirmar'.",
               "Genotyping arrays make many errors on rare variants (Weedon et al., BMJ 2021). Each rule below is tested; "
               "artifact rules win, and a rare P/LP variant with no other problem is marked 'confirmar' (to confirm)."),
            [{"label": tjoin("", ["✗ " if r["hit"] else "✓ ", r["rule"]]),
              "value": r["level"] if r["hit"] else tr("não disparou", "not triggered"),
              "highlight": r["hit"]} for r in rules] + [{"label": tr("resultado", "result"), "value": level}],
            code="qc_rules", status="warn" if level != "confiável" else "ok"))
    return {"sample": s, "steps": steps}


@router.get("/trace/variant/{vid}")
def trace_variant(vid: int):
    con = db()
    r = con.execute("SELECT * FROM variants WHERE id=?", (vid,)).fetchone()
    if not r:
        raise HTTPException(404)
    v = dict(r)
    sex = sample_sex(con)
    kind = "snv" if pg.allele_kind(v["ref"], v["alt"]) == "snv" else "indel"
    fam = present(con)
    per_sample = [trace_sample(con, v, s, sex.get(s, "F"), kind) for s in fam]

    shared = []
    af = v["af_exac"] if v["af_exac"] is not None else v["af_tgp"]
    shared.append(step(
        tr("Raridade", "Rarity"),
        tr("A frequência populacional vem do ClinVar (ExAC, senão 1000 Genomes). Rara = frequência < 1%. Sem frequência, "
           "uma variante patogênica é tratada como rara por precaução.",
           "The population frequency comes from ClinVar (ExAC, otherwise 1000 Genomes). Rare = frequency < 1%. Without a "
           "frequency, a pathogenic variant is treated as rare, to be safe."),
        [{"label": "ExAC", "value": "—" if v["af_exac"] is None else f"{v['af_exac'] * 100:.4f}%"},
         {"label": "1000 Genomes", "value": "—" if v["af_tgp"] is None else f"{v['af_tgp'] * 100:.4f}%"},
         {"label": tr("rara", "rare"), "value": tr("sim", "yes") if v["rare"] else tr("não", "no")}],
        status="warn" if af is None else "ok"))
    trio = "pai" in fam and "mae" in fam
    t = pg.transmission(v["chrom"], v["pai_dosage"], v["filho_dosage"], sex.get("filho", "M"),
                        d_mae=v["mae_dosage"], has_mae="mae" in fam)
    expl = tr("Cada pessoa recebe uma cópia de cada autossomo do pai e uma da mãe. Um genitor com dosagem 0 só pode passar "
              "0 cópias do ALT; com 2, passa sempre 1; com 1, passa 0 ou 1. A função testa quais combinações (pai + mãe) "
              "explicam a dosagem do filho. ",
              "Each person receives one copy of each autosome from the father and one from the mother. A parent with "
              "dosage 0 can only pass on 0 copies of the ALT; with 2, always passes 1; with 1, passes 0 or 1. The function "
              "tests which combinations (father + mother) explain the child's dosage. ")
    expl = tjoin("", [expl, tr(
        "Com o trio (pai, mãe e filho) quase sempre sobra uma só combinação, e a origem fica resolvida; ela só fica "
        "ambígua quando os três são heterozigotos. Se nenhuma combinação servir, há erro mendeliano: num chip, "
        "quase sempre é erro de genotipagem e raramente uma variante de novo.",
        "With the trio (father, mother and child) almost always only one combination is left, and the origin is "
        "resolved; it stays ambiguous only when all three are heterozygous. If no combination fits, there is a Mendelian "
        "error: on a chip it is almost always a genotyping error and rarely a de novo variant.") if trio else tr(
        "Sem um dos genitores, ele pode ter passado 0 ou 1, então a origem só sai por exclusão: se o filho tem 1 "
        "cópia e o genitor presente tem 0, ela veio do outro.",
        "Without one of the parents, that parent could have passed 0 or 1, so the origin can only be found by "
        "exclusion: if the child has 1 copy and the parent we have has 0, it came from the other one."),
        tr(" X em filho XY vem sempre da mãe; Y vem sempre do pai; o DNA mitocondrial vem da mãe.",
           " The X in an XY child always comes from the mother; Y always comes from the father; mitochondrial DNA "
           "comes from the mother.")])
    shared.append(step(
        tr("Origem do alelo no filho", "Origin of the allele in the child"), expl,
        [{"label": tr(f"dosagem {LABEL[s].lower()}", f"{LABEL_EN.get(s, s).lower()} dosage"),
          "value": tr("sem dado", "no data") if v[f"{s}_dosage"] is None else str(v[f"{s}_dosage"])}
         for s in fam] + [{"label": tr("resultado", "result"), "value": t}],
        code="transmission", status="warn" if str(t).startswith("inconsistente") else "ok"))

    names = {st["code"] for p in per_sample for st in p["steps"]} | {st["code"] for st in shared}
    return {"variant": {"id": v["id"], "rsid": v["rsid"], "gene": v["gene"]}, "samples": per_sample, "shared": shared,
            "code": {n: source(n) for n in names if n}}


# ---------------------------------------------------------------------------
# Passo a passo do APOE
# ---------------------------------------------------------------------------
@router.get("/trace/apoe")
def trace_apoe():
    con = db()
    table = [{"rs429358": a, "rs7412": b, "haplotipo": h} for (a, b), h in APOE_HAPLOTYPES.items()]
    out = []
    for s in present(con):
        gts, steps = {}, []
        data = []
        for rs, (chrom, pos) in APOE_SNPS.items():
            r = con.execute("SELECT probe, chrom, pos, gt FROM genotypes WHERE sample=? AND (rsid=? OR (chrom=? AND pos=?))",
                            (s, rs, chrom, pos)).fetchone()
            gts[rs] = r["gt"] if r else None
            data.append({"label": rs, "value": f"{r['probe']},{r['chrom']},{r['pos']},{r['gt']}" if r
                         else tr("não está no chip", "not on the chip")})
        steps.append(step(
            tr("Genótipos dos dois SNPs", "Genotypes of the two SNPs"),
            tr("O APOE tem três alelos comuns (ε2, ε3, ε4) definidos pela combinação de dois SNPs no mesmo gene: "
               "rs429358 e rs7412. Primeiro buscamos as duas linhas no arquivo bruto.",
               "APOE has three common alleles (ε2, ε3, ε4) defined by the combination of two SNPs in the same gene: "
               "rs429358 and rs7412. First we look up the two lines in the raw file."),
            data, status="ok" if all(gts.values()) else "stop"))
        if all(gts.values()):
            a, b = pg.norm_gt(gts["rs429358"]), pg.norm_gt(gts["rs7412"])
            het = [rs for rs, g in (("rs429358", a), ("rs7412", b)) if len(g) == 2 and g[0] != g[1]]
            h1 = het[0] if het else ""
            expl = {0: tr("Os dois SNPs são homozigotos, então os dois cromossomos carregam o mesmo haplótipo: basta ler a "
                          "tabela uma vez e repetir.",
                          "Both SNPs are homozygous, so both chromosomes carry the same haplotype: just read the table "
                          "once and repeat it."),
                    1: tr(f"Só {h1} é heterozigoto. Então um cromossomo leva uma letra e o outro a outra, "
                          "e o SNP homozigoto é igual nos dois: cada cromossomo vira uma linha da tabela.",
                          f"Only {h1} is heterozygous. So one chromosome carries one letter and the other chromosome the "
                          "other letter, and the homozygous SNP is the same on both: each chromosome becomes one row of "
                          "the table."),
                    2: tr("Os dois SNPs são heterozigotos. Sem saber a fase (qual letra está em qual cromossomo) há duas "
                          "combinações possíveis: ε2/ε4 (comum) ou ε1/ε3 (raríssima).",
                          "Both SNPs are heterozygous. Without knowing the phase (which letter is on which chromosome) "
                          "there are two possible combinations: ε2/ε4 (common) or ε1/ε3 (very rare).")}[len(het)]
            steps.append(step(tr("Montagem dos haplótipos", "Building the haplotypes"), expl,
                              [{"label": "rs429358", "value": a}, {"label": "rs7412", "value": b}],
                              status="warn" if len(het) == 2 else "ok"))
        res = pg.apoe_genotype(gts["rs429358"], gts["rs7412"])
        steps.append(step(tr("Resultado", "Result"), res["status"],
                          [{"label": tr("genótipo APOE", "APOE genotype"),
                            "value": res["genotype"] or tr("não determinável", "not determinable")}],
                          code="apoe_genotype", status="ok" if res["genotype"] else "stop"))
        out.append({"sample": s, "steps": steps})
    return {"table": table, "samples": out, "code": {"apoe_genotype": source("apoe_genotype")}}


# ---------------------------------------------------------------------------
# Console SQL somente leitura
# ---------------------------------------------------------------------------
ALLOWED = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE}
MAX_ROWS = 1000
TIMEOUT_S = 15


def _authorizer(action, arg1, arg2, dbname, source_):
    # Só leitura: nada de ATTACH, PRAGMA, escrita, criação de tabelas etc.
    if action in ALLOWED:
        return sqlite3.SQLITE_OK
    # Exceções internas do FTS5 ao abrir o índice (o arquivo está aberto em mode=ro, então nada é gravado)
    if action == sqlite3.SQLITE_UPDATE and arg1 == "sqlite_master":
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_PRAGMA and arg1 == "data_version":
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def run_sql(sql: str, max_rows: int = MAX_ROWS) -> dict:
    sql = sql.strip().rstrip(";").strip()
    if not sql:
        raise HTTPException(400, tr("Consulta vazia.", "Empty query."))
    con = db()
    con.row_factory = None
    con.set_authorizer(_authorizer)
    t0 = time.monotonic()
    con.set_progress_handler(lambda: int(time.monotonic() - t0 > TIMEOUT_S), 10_000)
    try:
        cur = con.execute(sql)
        cols = [c[0] for c in cur.description] if cur.description else []
        data = cur.fetchmany(max_rows + 1)
    except sqlite3.Warning:
        raise HTTPException(400, tr("Envie uma única consulta por vez.", "Send only one query at a time."))
    except sqlite3.DatabaseError as e:
        msg = str(e)
        if "interrupted" in msg:
            msg = tr(f"Consulta interrompida: passou de {TIMEOUT_S} s. Dica: filtre com WHERE ou use LIMIT.",
                     f"Query interrupted: it took more than {TIMEOUT_S} s. Tip: filter with WHERE or use LIMIT.")
        elif "not authorized" in msg:
            msg = tr("Só consultas de leitura (SELECT / WITH) são permitidas.",
                     "Only read-only queries (SELECT / WITH) are allowed.")
        raise HTTPException(400, msg)
    finally:
        con.close()
    return {"columns": cols, "rows": [list(r) for r in data[:max_rows]], "truncated": len(data) > max_rows,
            "ms": round((time.monotonic() - t0) * 1000)}


class SqlReq(BaseModel):
    sql: str


@router.post("/sql")
def sql(req: SqlReq):
    return run_sql(req.sql)


@router.get("/schema")
def schema():
    con = db()
    out = []
    for r in con.execute("SELECT name, type FROM sqlite_master WHERE type IN ('table','view') AND name NOT LIKE 'sqlite_%' "
                         "AND name NOT LIKE 'variants_fts_%' ORDER BY name"):
        cols = [{"name": c[1], "type": c[2]} for c in con.execute(f"PRAGMA table_info('{r['name']}')")]
        n = con.execute(f"SELECT COUNT(*) FROM '{r['name']}'").fetchone()[0]
        out.append({"name": r["name"], "rows": n, "columns": cols})
    comments = parse_schema_comments()
    for t in out:
        t["comment"] = schema_tr(comments.get(t["name"], {}).get("_table", ""))
        for c in t["columns"]:
            c["comment"] = schema_tr(comments.get(t["name"], {}).get(c["name"], ""))
    return out


# Inglês dos comentários do schema.sql (o arquivo fica em português; a chave é o comentário exato).
# Comentário novo sem entrada aqui aparece em português também no modo inglês.
SCHEMA_EN = {
    "Metadados do processamento (datas e versões das referências)":
        "Processing metadata (dates and versions of the references)",
    "Amostras carregadas": "Loaded samples",
    "'pai' | 'mae' | 'filho' (só quem tem arquivo em gen/: father, mother, me)":
        "'pai' (father) | 'mae' (mother) | 'filho' (child) (only those with a file in gen/: father, mother, me)",
    "inferido por chamadas em Y / heterozigose em X": "inferred from calls on Y / heterozygosity on X",
    "Genótipos brutos completos (consulta de qualquer rsID na UI)":
        "Complete raw genotypes (lookup of any rsID in the UI)",
    "ID original do chip (rs…, Affx-…, ilmnseq_rs…)": "original chip ID (rs…, Affx-…, ilmnseq_rs…)",
    "rsID normalizado (NULL se a sonda não tem rsID)": "normalized rsID (NULL if the probe has no rsID)",
    "como veio no arquivo (AG, GA, --, II, DD, A…)": "as it came in the file (AG, GA, --, II, DD, A…)",
    "Base leve: variantes do chip com anotação ClinVar relevante (ou em genes EOAD)":
        "Lightweight table: chip variants with a relevant ClinVar annotation (or in EOAD genes)",
    "VariationID (VCV)": "VariationID (VCV)",
    "significado clínico (texto ClinVar)": "clinical significance (ClinVar text)",
    "0–4 (nível de revisão ClinVar)": "0–4 (ClinVar review level)",
    "1 se AF < 1% (ou sem AF e P/LP)": "1 if AF < 1% (or no AF and P/LP)",
    "confiável | confirmar | artefato provável (só quando portador)":
        "confiável (reliable) | confirmar (to confirm) | artefato provável (likely artifact) (only when a carrier)",
    "colunas da mãe ficam NULL se gen/mother.csv não existir": "the mother's columns are NULL if gen/mother.csv does not exist",
    "origem do alelo variante no filho (paterna, materna, ambígua…)":
        "origin of the variant allele in the child (paterna = paternal, materna = maternal, ambígua = ambiguous…)",
    "Índice de busca textual (FTS5) sobre variants: use variants_fts MATCH '...'":
        "Full-text search index (FTS5) over variants: use variants_fts MATCH '...'",
    "Genes RefSeq (hg19) para navegação regional": "RefSeq genes (hg19) for browsing by region",
    "Bandas citogenéticas (ideograma)": "Cytogenetic bands (ideogram)",
    "Farmacogenômica (PharmGKB/ClinPGx clinical annotations, nível 1A–3)":
        "Pharmacogenomics (PharmGKB/ClinPGx clinical annotations, level 1A–3)",
    "JSON {genótipo: texto}": "JSON {genotype: text}",
    "Painéis temáticos definidos em panels/*.yaml (um registro por arquivo)":
        "Thematic panels defined in panels/*.yaml (one record per file)",
    "Marcadores dos painéis kind=markers (metabolismo, características…): genótipo e interpretação por pessoa":
        "Markers of the kind=markers panels (metabolism, traits…): genotype and interpretation per person",
    "alelos na fita +; dosage conta as cópias de 'effect'": "alleles on the + strand; dosage counts the copies of 'effect'",
    "forte | moderada | fraca": "forte (strong) | moderada (moderate) | fraca (weak)",
    "JSON: textos para 0, 1 e 2 cópias": "JSON: texts for 0, 1 and 2 copies",
    "Genes dos painéis kind=genes (ACMG SF, portador): cobertura do chip e status por pessoa":
        "Genes of the kind=genes panels (ACMG SF, carrier): chip coverage and status per person",
    "todas | bialelico | homozigoto:rsNNN (o que conta como achado)":
        "todas (all) | bialelico (biallelic) | homozigoto:rsNNN (homozygous) (what counts as a finding)",
    "regra especial e ponto cego conhecido do chip": "special rule and known blind spot of the chip",
    "variantes P/LP conhecidas no ClinVar (no gene inteiro)": "P/LP variants known in ClinVar (in the whole gene)",
    "achado | portador | artefato | nada":
        "achado (finding, to confirm) | portador (carrier) | artefato (artifact) | nada (nothing)",
    "texto explicativo; JSON das chamadas P/LP com o alelo": "explanatory text; JSON of the P/LP calls with the allele",
    "risco reprodutivo quando pai e mãe carregam variantes no mesmo gene":
        "reproductive risk when father and mother carry variants in the same gene",
    "Relatórios consolidados em JSON (auditoria EOAD; QC de herança por dupla genitor→filho e do trio)":
        "Consolidated JSON reports (EOAD audit; inheritance QC per parent→child pair and for the trio)",
    "com ?lang=en a API troca cada texto pelo inglês (busca exata). Valores-chave (QC, nível, evidência) não entram aqui.":
        "with ?lang=en the API swaps each text for its English version (exact match). Key values (QC, level, "
        "evidence) are not stored here.",
}


def schema_tr(comment: str):
    return tr(comment, SCHEMA_EN[comment]) if comment in SCHEMA_EN else comment


def parse_schema_comments() -> dict:
    """Lê os comentários '-- ...' do schema.sql para documentar tabelas e colunas na UI."""
    out: dict[str, dict] = {}
    text = (Path(__file__).parent / "schema.sql").read_text(encoding="utf-8")
    current, pending = None, ""
    for line in text.splitlines():
        s = line.strip()
        m = re.match(r"CREATE (?:VIRTUAL )?TABLE (\w+)", s)
        if m:
            current = m.group(1)
            out.setdefault(current, {})["_table"] = pending
            pending = ""
            for col, com in re.findall(r"(\w+)\s+\w+[^,]*?--\s*(.+)$", s):
                out[current][col] = com
            continue
        if s.startswith("--"):
            pending = s.lstrip("- ").strip()
            continue
        if current is None and s:
            pending = ""
        if current and "--" in s:
            code, com = s.split("--", 1)
            names = re.findall(r"(\w+)\s+(?:TEXT|INTEGER|REAL)", code)
            if names:
                out[current][names[-1]] = com.strip()
        if s.startswith(");"):
            current = None
    return out


# ---------------------------------------------------------------------------
# Exercícios
# ---------------------------------------------------------------------------
def _norm_rows(rows: list[list], ordered: bool) -> list[tuple]:
    def cell(x):
        if isinstance(x, float):
            return round(x, 3)
        return x
    out = [tuple(cell(c) for c in r) for r in rows]
    return out if ordered else sorted(out, key=repr)


@router.get("/exercises")
def exercises():
    return [{k: e[k] for k in ("id", "level", "topic", "title", "question", "hint", "tables")} for e in EXERCISES]


class CheckReq(BaseModel):
    id: str
    sql: str


@router.post("/check")
def check(req: CheckReq):
    ex = next((e for e in EXERCISES if e["id"] == req.id), None)
    if not ex:
        raise HTTPException(404)
    got = run_sql(req.sql, max_rows=5000)
    exp = run_sql(ex["solution"], max_rows=5000)
    ordered = ex.get("ordered", False)
    a, b = _norm_rows(got["rows"], ordered), _norm_rows(exp["rows"], ordered)
    ok = a == b
    msg = tr("Correto!", "Correct!")
    if not ok:
        # mesma informação com colunas em outra ordem também vale
        if len(got["columns"]) == len(exp["columns"]):
            ok = sorted(map(lambda r: tuple(sorted(map(repr, r))), a)) == sorted(map(lambda r: tuple(sorted(map(repr, r))), b))
            msg = tr("Correto (colunas em outra ordem).", "Correct (columns in a different order).") if ok else ""
        if not ok:
            if len(got["columns"]) != len(exp["columns"]):
                msg = tr(f"O resultado esperado tem {len(exp['columns'])} coluna(s); o seu tem {len(got['columns'])}.",
                         f"The expected result has {len(exp['columns'])} column(s); yours has {len(got['columns'])}.")
            elif len(a) != len(b):
                msg = tr(f"O resultado esperado tem {len(b)} linha(s); o seu tem {len(a)}.",
                         f"The expected result has {len(b)} row(s); yours has {len(a)}.")
            else:
                msg = tr("Mesmo número de linhas, mas os valores diferem."
                         + (" A ordem das linhas importa neste exercício." if ordered else ""),
                         "Same number of rows, but the values differ."
                         + (" The order of the rows matters in this exercise." if ordered else ""))
    return {"correct": ok, "message": msg, "result": got, "expected_rows": len(exp["rows"]),
            "expected_columns": exp["columns"]}


@router.get("/exercises/{eid}/solution")
def solution(eid: str):
    ex = next((e for e in EXERCISES if e["id"] == eid), None)
    if not ex:
        raise HTTPException(404)
    return {"sql": ex["solution"], "explanation": ex["explanation"]}


# ---------------------------------------------------------------------------
# Notebooks
# ---------------------------------------------------------------------------
# Inglês do título e da descrição de cada notebook (os notebooks continuam em português).
NOTEBOOKS_EN = {
    "01_arquivo_bruto.ipynb": (
        "01 · Exploring the raw Genera file",
        "First contact with the data: the CSV format, how many probes there are per chromosome, what a probe with no "
        "call is, how to calculate the call rate and how to infer the sample's sex from the genotypes alone. **You will "
        "learn:** to read a genotype file with pandas, group and count, and the basic quality-control (QC) metrics of a "
        "genotyping array. **Related app panel:** Overview. (Notebook written in Portuguese.)"),
    "02_alelos_e_fita.ipynb": (
        "02 · Alleles, normalization and DNA strand",
        "Why `GA` and `AG` are the same genotype, what the complementary strand is, why two chips can report different "
        "letters for the same position, and what palindromic SNPs (A/T and C/G) are. **You will learn:** to handle DNA "
        "strings in Python (complement, reverse complement), compare two files by position and understand one of the "
        "most common mistakes when combining genetic data. (Notebook written in Portuguese.)"),
    "03_heranca_pai_filho.ipynb": (
        "03 · Inheritance: IBS, Mendelian errors and the Punnett square",
        "How to confirm the father-child relationship using genotypes alone, what identity by state (IBS) is, how to "
        "find Mendelian errors and how to find out which of the child's alleles came from the father. **You will "
        "learn:** self-joins on genomic data, counting shared alleles and Mendelian probability. **Related app "
        "panel:** Inheritance. (Notebook written in Portuguese.)"),
    "04_anotacao_clinvar.ipynb": (
        "04 · Annotating with ClinVar from the VCF",
        "The app cross-references the genotypes with ClinVar. Here you do the same by hand: read the compressed VCF "
        "file, understand the columns and the INFO field, filter the chip positions, calculate the dosage of the "
        "alternative allele and check that the result matches the pipeline's. **You will learn:** the VCF format, "
        "streaming large files and joining annotations with genotypes. **Related app panel:** ClinVar. "
        "(Notebook written in Portuguese.)"),
    "05_falsos_positivos_chip.ipynb": (
        "05 · Why the chip \"finds\" so many pathogenic variants",
        "Genotyping arrays are great for common SNPs, but have a high false-positive rate for rare variants "
        "([Weedon et al., BMJ 2021](https://www.bmj.com/content/372/n214)). In this notebook you reproduce, with "
        "pandas, the QC rules the app uses to mark calls as **confirmar** (to confirm) or **artefato provável** "
        "(likely artifact). **You will learn:** quality-control reasoning, allele frequency and why a chip \"finding\" "
        "needs confirmation. (Notebook written in Portuguese.)"),
    "06_farmacogenomica.ipynb": (
        "06 · Pharmacogenomics: from SNP to metabolizer phenotype",
        "How genetic variants change the response to medicines. You will explore the PharmGKB annotations and build, "
        "step by step, a teaching \"caller\" of star alleles for CYP2C19 (clopidogrel, antidepressants) following the "
        "logic of the CPIC guidelines. **You will learn:** evidence levels, star alleles, diplotype → phenotype, and the "
        "limitations of doing this with a genotyping array. (Notebook written in Portuguese.)"),
}


@router.get("/notebooks")
def notebooks():
    out = []
    for p in sorted(NB_DIR.glob("*.ipynb")):
        try:
            nb = json.loads(p.read_text(encoding="utf-8"))
            first = next((c for c in nb["cells"] if c["cell_type"] == "markdown"), None)
            text = "".join(first["source"]) if first else ""
            title = next((ln.lstrip("# ").strip() for ln in text.splitlines() if ln.startswith("#")), p.stem)
            desc = " ".join(ln.strip() for ln in text.splitlines()[1:] if ln.strip() and not ln.startswith("#"))[:400]
        except (OSError, ValueError, KeyError):
            title, desc = p.stem, ""
        en = NOTEBOOKS_EN.get(p.name)
        if en:
            title, desc = tr(title, en[0]), tr(desc, en[1]) if desc else desc
        out.append({"file": f"notebooks/{p.name}", "title": title, "description": desc})
    return out
