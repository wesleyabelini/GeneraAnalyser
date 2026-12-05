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
from panels import APOE_HAPLOTYPES, APOE_SNPS

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "genome.db"
NB_DIR = ROOT / "notebooks"
LABEL = pg.LABELS

router = APIRouter(prefix="/api/learn")


def db() -> sqlite3.Connection:
    if not DB_PATH.exists():
        raise HTTPException(503, "Banco não encontrado. Rode: py backend/process_genome.py")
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
        raise HTTPException(404, f"Função '{name}' não está na lista didática")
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

    # 1. linhas brutas
    if not raw:
        steps.append(step(
            "Linha no arquivo bruto",
            f"Nenhuma sonda do chip de {LABEL[s]} tem o {v['rsid'] or 'rsID'} nem a posição chr{v['chrom']}:{v['pos']}. "
            "Um microarranjo só mede as posições que foram desenhadas no chip, então este locus não foi medido.",
            status="stop"))
        return {"sample": s, "steps": steps}
    lines = [{"label": "RSID,CHROMOSOME,POSITION,RESULT", "value": f"{r['probe']},{r['chrom']},{r['pos']},{r['gt']}",
              "highlight": r["probe"] == chosen_probe and r["gt"] == stored_gt} for r in raw]
    steps.append(step(
        "Linha no arquivo bruto",
        "O arquivo da Genera tem uma linha por sonda do chip: o identificador da sonda, o cromossomo, a posição "
        "(GRCh37) e o genótipo medido. Estas são as linhas que batem com a variante (em destaque a usada).",
        lines))

    # 2. seleção da sonda
    sel = next((r for r in raw if r["probe"] == chosen_probe and r["gt"] == stored_gt), raw[0])
    by_rsid = sel["rsid"] == v["rsid"] and v["rsid"] is not None
    norm = pg.norm_rsid(sel["probe"])
    steps.append(step(
        "Seleção da sonda",
        ("A sonda foi encontrada pelo rsID. " if by_rsid else "A sonda foi encontrada pela posição (o rsID não bateu). ")
        + (f"O ID original '{sel['probe']}' foi normalizado para '{norm}' com a expressão regular (rs\\d+)$, "
           "porque cada fabricante de chip escreve o ID de um jeito." if sel["probe"] != norm and norm else "")
        + (f" Havia {len(raw)} candidatas; a função prefere uma sonda do mesmo tipo da variante ({kind})." if len(raw) > 1 else ""),
        [{"label": "sonda", "value": sel["probe"]}, {"label": "rsID normalizado", "value": norm or "—"},
         {"label": "busca", "value": "por rsID" if by_rsid else "por posição"}],
        code="Sample.lookup"))

    gt = sel["gt"]
    # 3. tipo
    k = pg.gt_kind(gt)
    kind_txt = {"nocall": "sem chamada: o equipamento não conseguiu decidir o genótipo",
                "snv": "SNV: letras A/C/G/T", "indel": "indel: o chip usa I (inserção) e D (deleção)",
                "other": "formato desconhecido"}[k]
    steps.append(step("Tipo de chamada", f"'{gt}' → {kind_txt}.", [{"label": "gt_kind", "value": k}],
                      code="gt_kind", status="stop" if k == "nocall" else "ok"))
    if k == "nocall":
        return {"sample": s, "steps": steps}

    # 4. normalização
    ng = pg.norm_gt(gt)
    steps.append(step(
        "Normalização do genótipo",
        "Um genótipo não tem ordem (GA e AG são a mesma coisa), então os alelos são ordenados para comparar. "
        + ("Uma letra só significa hemizigoto: uma única cópia do cromossomo (X ou Y em homens, MT)." if len(gt) == 1 else ""),
        [{"label": "bruto", "value": gt}, {"label": "normalizado", "value": ng}], code="norm_gt"))

    # 5. REF/ALT
    ref, alt = v["ref"], v["alt"]
    ak = pg.allele_kind(ref, alt)
    pal = ak == "snv" and {ref, alt} in ({"A", "T"}, {"C", "G"})
    steps.append(step(
        "Alelos de referência (ClinVar)",
        f"O ClinVar descreve a variante na fita + do genoma: REF é a base do genoma de referência e ALT é a "
        f"base alterada. Tipo: {ak}."
        + (" Atenção: este SNP é palindrômico (A/T ou C/G). O complemento de A é T e de C é G, então não dá para "
           "saber pela letra se o chip leu a fita + ou a fita −. O pipeline assume a fita +." if pal else ""),
        [{"label": "REF", "value": ref}, {"label": "ALT", "value": alt}, {"label": "tipo", "value": ak}],
        code="allele_kind", status="warn" if pal else "ok"))

    # 6. fita
    d, note = pg.dosage(gt, ref, alt)
    if ak == "snv" and k == "snv":
        comp = gt.translate(pg.COMP)
        if set(gt) <= {ref, alt}:
            txt, st = f"As letras de '{gt}' estão em {{{ref}, {alt}}}: o chip leu a mesma fita do ClinVar.", "ok"
            data = [{"label": "letras", "value": "".join(sorted(set(gt)))}, {"label": "REF/ALT", "value": f"{ref}/{alt}"}]
        elif set(comp) <= {ref, alt}:
            txt, st = (f"As letras de '{gt}' não estão em {{{ref}, {alt}}}, mas o complemento ('{comp}': A↔T, C↔G) está. "
                       "O chip leu a fita oposta, então o genótipo é complementado antes de contar.", "warn")
            data = [{"label": "bruto", "value": gt}, {"label": "complemento", "value": comp}]
        else:
            txt, st = (f"Nem '{gt}' nem o complemento '{comp}' cabem em {{{ref}, {alt}}}. O alelo medido não é o "
                       "descrito pelo ClinVar (outro alelo no mesmo locus ou erro de sonda).", "warn")
            data = [{"label": "bruto", "value": gt}, {"label": "complemento", "value": comp}]
        steps.append(step("Comparação com REF/ALT e fita", txt, data, code="dosage", status=st))
    elif ak in ("deletion", "insertion"):
        steps.append(step(
            "Indel no chip",
            f"Para indels o chip não escreve as bases: usa I (inserção) e D (deleção). Esta variante é uma "
            f"{'deleção' if ak == 'deletion' else 'inserção'}, então o alelo ALT é '{'D' if ak == 'deletion' else 'I'}'.",
            [{"label": "genótipo", "value": gt}], code="dosage", status="ok" if k == "indel" else "stop"))

    # 7. dosagem
    if d is None:
        steps.append(step("Dosagem do ALT", f"Não calculada: {note}.", code="dosage", status="stop"))
    else:
        steps.append(step(
            "Dosagem do ALT",
            "A dosagem é o número de cópias do alelo ALT (0, 1 ou 2). É o número usado em todas as análises seguintes.",
            [{"label": "dosagem", "value": str(d)}] + ([{"label": "nota", "value": note}] if note else []), code="dosage"))
        z = pg.zygosity(gt, d, v["chrom"], sex)
        steps.append(step(
            "Zigosidade",
            f"Com dosagem {d}" + (f" num indivíduo {'XY' if sex == 'M' else 'XX'}" if v["chrom"] in ("X", "Y", "MT") else "")
            + f": {z}. Heterozigoto = uma cópia de cada alelo; homozigoto = duas cópias iguais; hemizigoto = só existe "
              "uma cópia do cromossomo.",
            [{"label": "zigosidade", "value": z or "—"}], code="zygosity"))

    # conferência com o banco
    if d != v.get(f"{s}_dosage"):
        steps.append(step("Conferência", f"O valor recalculado ({d}) difere do banco ({v.get(f'{s}_dosage')}). "
                                         "Reprocesse com py backend/process_genome.py.", status="warn"))

    # 8. QC
    if d:
        rules = pg.qc_rules(v, s, sex, kind)
        level, _ = pg.qc_level(rules)
        steps.append(step(
            "Controle de qualidade da chamada",
            "Microarranjos erram muito em variantes raras (Weedon et al., BMJ 2021). Cada regra abaixo é testada; "
            "regras de artefato vencem, e uma variante P/LP rara sem outro problema fica como 'confirmar'.",
            [{"label": ("✗ " if r["hit"] else "✓ ") + r["rule"], "value": r["level"] if r["hit"] else "não disparou",
              "highlight": r["hit"]} for r in rules] + [{"label": "resultado", "value": level}],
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
        "Raridade",
        "A frequência populacional vem do ClinVar (ExAC, senão 1000 Genomes). Rara = frequência < 1%. Sem frequência, "
        "uma variante patogênica é tratada como rara por precaução.",
        [{"label": "ExAC", "value": "—" if v["af_exac"] is None else f"{v['af_exac'] * 100:.4f}%"},
         {"label": "1000 Genomes", "value": "—" if v["af_tgp"] is None else f"{v['af_tgp'] * 100:.4f}%"},
         {"label": "rara", "value": "sim" if v["rare"] else "não"}],
        status="warn" if af is None else "ok"))
    trio = "pai" in fam and "mae" in fam
    t = pg.transmission(v["chrom"], v["pai_dosage"], v["filho_dosage"], sex.get("filho", "M"),
                        d_mae=v["mae_dosage"], has_mae="mae" in fam)
    expl = ("Cada pessoa recebe uma cópia de cada autossomo do pai e uma da mãe. Um genitor com dosagem 0 só pode passar "
            "0 cópias do ALT; com 2, passa sempre 1; com 1, passa 0 ou 1. A função testa quais combinações (pai + mãe) "
            "explicam a dosagem do filho. ")
    expl += ("Com o trio (pai, mãe e filho) quase sempre sobra uma só combinação, e a origem fica resolvida; ela só fica "
             "ambígua quando os três são heterozigotos. Se nenhuma combinação servir, há erro mendeliano: num chip, "
             "quase sempre é erro de genotipagem e raramente uma variante de novo." if trio else
             "Sem um dos genitores, ele pode ter passado 0 ou 1, então a origem só sai por exclusão: se o filho tem 1 "
             "cópia e o genitor presente tem 0, ela veio do outro.")
    expl += " X em filho XY vem sempre da mãe; Y vem sempre do pai; o DNA mitocondrial vem da mãe."
    shared.append(step(
        "Origem do alelo no filho", expl,
        [{"label": f"dosagem {LABEL[s].lower()}", "value": "sem dado" if v[f"{s}_dosage"] is None else str(v[f"{s}_dosage"])}
         for s in fam] + [{"label": "resultado", "value": t}],
        code="transmission", status="warn" if t.startswith("inconsistente") else "ok"))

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
            data.append({"label": rs, "value": f"{r['probe']},{r['chrom']},{r['pos']},{r['gt']}" if r else "não está no chip"})
        steps.append(step(
            "Genótipos dos dois SNPs",
            "O APOE tem três alelos comuns (ε2, ε3, ε4) definidos pela combinação de dois SNPs no mesmo gene: "
            "rs429358 e rs7412. Primeiro buscamos as duas linhas no arquivo bruto.",
            data, status="ok" if all(gts.values()) else "stop"))
        if all(gts.values()):
            a, b = pg.norm_gt(gts["rs429358"]), pg.norm_gt(gts["rs7412"])
            het = [rs for rs, g in (("rs429358", a), ("rs7412", b)) if len(g) == 2 and g[0] != g[1]]
            expl = {0: "Os dois SNPs são homozigotos, então os dois cromossomos carregam o mesmo haplótipo: basta ler a "
                       "tabela uma vez e repetir.",
                    1: f"Só {het[0] if het else ''} é heterozigoto. Então um cromossomo leva uma letra e o outro a outra, "
                       "e o SNP homozigoto é igual nos dois: cada cromossomo vira uma linha da tabela.",
                    2: "Os dois SNPs são heterozigotos. Sem saber a fase (qual letra está em qual cromossomo) há duas "
                       "combinações possíveis: ε2/ε4 (comum) ou ε1/ε3 (raríssima)."}[len(het)]
            steps.append(step("Montagem dos haplótipos", expl,
                              [{"label": "rs429358", "value": a}, {"label": "rs7412", "value": b}],
                              status="warn" if len(het) == 2 else "ok"))
        res = pg.apoe_genotype(gts["rs429358"], gts["rs7412"])
        steps.append(step("Resultado", res["status"], [{"label": "genótipo APOE", "value": res["genotype"] or "não determinável"}],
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
        raise HTTPException(400, "Consulta vazia.")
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
        raise HTTPException(400, "Envie uma única consulta por vez.")
    except sqlite3.DatabaseError as e:
        msg = str(e)
        if "interrupted" in msg:
            msg = f"Consulta interrompida: passou de {TIMEOUT_S} s. Dica: filtre com WHERE ou use LIMIT."
        elif "not authorized" in msg:
            msg = "Só consultas de leitura (SELECT / WITH) são permitidas."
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
        t["comment"] = comments.get(t["name"], {}).get("_table", "")
        for c in t["columns"]:
            c["comment"] = comments.get(t["name"], {}).get(c["name"], "")
    return out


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
    msg = "Correto!"
    if not ok:
        # mesma informação com colunas em outra ordem também vale
        if len(got["columns"]) == len(exp["columns"]):
            ok = sorted(map(lambda r: tuple(sorted(map(repr, r))), a)) == sorted(map(lambda r: tuple(sorted(map(repr, r))), b))
            msg = "Correto (colunas em outra ordem)." if ok else ""
        if not ok:
            if len(got["columns"]) != len(exp["columns"]):
                msg = f"O resultado esperado tem {len(exp['columns'])} coluna(s); o seu tem {len(got['columns'])}."
            elif len(a) != len(b):
                msg = f"O resultado esperado tem {len(b)} linha(s); o seu tem {len(a)}."
            else:
                msg = "Mesmo número de linhas, mas os valores diferem." + (" A ordem das linhas importa neste exercício." if ordered else "")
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
        out.append({"file": f"notebooks/{p.name}", "title": title, "description": desc})
    return out
