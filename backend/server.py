"""
server.py — API local (FastAPI) sobre data/genome.db + proxy para o LLM local.

Escuta apenas em 127.0.0.1. Sem telemetria, sem chamadas externas.

    py -m uvicorn server:app --app-dir backend --host 127.0.0.1 --port 8000
"""
from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import llm
from learn import router as learn_router

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "genome.db"
DIST = ROOT / "frontend" / "dist"
CHROMS = [str(i) for i in range(1, 23)] + ["X", "Y", "MT"]
RELEVANT = ("pathogenic", "likely_pathogenic", "risk_factor", "drug_response", "protective", "association",
            "conflicting_pathogenic")
FAMILY = ("pai", "mae", "filho")
LABELS = {"pai": "Pai", "mae": "Mãe", "filho": "Filho"}

app = FastAPI(title="GeneraAnalyser — Navegador de Genômica Pessoal", docs_url="/api/docs", openapi_url="/api/openapi.json")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["*"], allow_headers=["*"], expose_headers=["X-Context-Sources"])
app.include_router(learn_router)  # trilha de aprendizado: passo a passo, console SQL, exercícios, notebooks


def db() -> sqlite3.Connection:
    if not DB_PATH.exists():
        raise HTTPException(503, "Banco não encontrado. Rode: py backend/process_genome.py")
    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True, check_same_thread=False)
    con.row_factory = sqlite3.Row
    return con


def rows(cur) -> list[dict]:
    return [dict(r) for r in cur.fetchall()]


def report(con, name: str) -> dict:
    r = con.execute("SELECT json FROM reports WHERE name=?", (name,)).fetchone()
    return json.loads(r["json"]) if r else {}


# ---------------------------------------------------------------------------
# Links externos (abertos pelo usuário no navegador — nada é enviado automaticamente)
# ---------------------------------------------------------------------------
def links(rsid: str | None, gene: str | None, clinvar_id: int | None = None) -> dict:
    out = {}
    if rsid:
        out["SNPedia"] = f"https://www.snpedia.com/index.php/{rsid}"
        out["dbSNP"] = f"https://www.ncbi.nlm.nih.gov/snp/{rsid}"
        out["PharmGKB"] = f"https://www.pharmgkb.org/rsid/{rsid}"
        out["ClinVar"] = (f"https://www.ncbi.nlm.nih.gov/clinvar/variation/{clinvar_id}/" if clinvar_id
                          else f"https://www.ncbi.nlm.nih.gov/clinvar/?term={rsid}")
    elif clinvar_id:
        out["ClinVar"] = f"https://www.ncbi.nlm.nih.gov/clinvar/variation/{clinvar_id}/"
    if gene:
        out["GeneCards"] = f"https://www.genecards.org/cgi-bin/carddisp.pl?gene={gene}"
    return out


def with_links(v: dict) -> dict:
    v["links"] = links(v.get("rsid"), v.get("gene"), v.get("clinvar_id"))
    return v


def present(con) -> list[str]:
    """Amostras presentes no banco, na ordem pai, mãe, filho (a mãe é opcional)."""
    have = {r[0] for r in con.execute("SELECT id FROM samples")}
    return [s for s in FAMILY if s in have]


def any_carrier(samples: list[str]) -> str:
    return "(" + " OR ".join(f"{s}_dosage>0" for s in samples) + ")"


def carrier_clause(sample: str, include_artifacts: bool) -> str:
    c = f"{sample}_dosage > 0"
    if not include_artifacts:
        c += f" AND COALESCE({sample}_qc,'') != 'artefato provável'"
    return f"({c})"


# ---------------------------------------------------------------------------
# Resumo / ideograma / região
# ---------------------------------------------------------------------------
@app.get("/api/summary")
def summary():
    con = db()
    meta = {r["key"]: r["value"] for r in con.execute("SELECT * FROM meta")}
    fam = present(con)
    samples = rows(con.execute("SELECT id,label,file,n_rows,n_called,n_nocall,call_rate,sex,chip,stats_json FROM samples"))
    samples.sort(key=lambda s: FAMILY.index(s["id"]))
    for s in samples:
        s["stats"] = json.loads(s.pop("stats_json"))
    counts = {}
    for s in fam:
        counts[s] = {r["sig_class"]: {"total": r["n"], "confiavel": r["ok"], "confirmar": r["conf"], "artefato": r["art"]}
                     for r in con.execute(f"""
            SELECT sig_class, COUNT(*) n,
                   SUM({s}_qc='confiável') ok, SUM({s}_qc='confirmar') conf, SUM({s}_qc='artefato provável') art
            FROM variants WHERE {s}_dosage > 0 GROUP BY sig_class""")}
    qc = report(con, "inheritance_qc")
    for d in [*qc.get("duos", {}).values(), qc.get("trio") or {}]:
        d.pop("per_chrom", None)
    eoad = report(con, "eoad")
    return {
        "meta": meta, "family": fam, "samples": samples, "carrier_counts": counts,
        "n_annotated": con.execute("SELECT COUNT(*) FROM variants").fetchone()[0],
        "n_pgx": con.execute("SELECT COUNT(*) FROM pgx").fetchone()[0],
        "inheritance_qc": qc, "apoe": eoad.get("apoe"),
    }


@app.get("/api/ideogram")
def ideogram(bin_mb: float = 2.0, include_artifacts: bool = False):
    con = db()
    bands = rows(con.execute("SELECT chrom,start,end,name,stain FROM cytobands"))
    size = int(bin_mb * 1_000_000)
    bins: dict = {}
    for s in present(con):
        q = f"""SELECT chrom, pos / {size} AS b, COUNT(*) n,
                       SUM(sig_class IN ('pathogenic','likely_pathogenic')) plp
                FROM variants WHERE {carrier_clause(s, include_artifacts)}
                  AND sig_class IN ({','.join('?' * len(RELEVANT))})
                GROUP BY chrom, b"""
        for r in con.execute(q, RELEVANT):
            bins.setdefault(r["chrom"], {}).setdefault(r["b"], {"start": r["b"] * size + 1, "end": (r["b"] + 1) * size})
            bins[r["chrom"]][r["b"]][s] = r["n"]
            bins[r["chrom"]][r["b"]][f"{s}_plp"] = r["plp"]
    for r in con.execute(f"SELECT chrom, pos / {size} AS b, COUNT(*) n FROM variants GROUP BY chrom, b"):
        bins.setdefault(r["chrom"], {}).setdefault(r["b"], {"start": r["b"] * size + 1, "end": (r["b"] + 1) * size})
        bins[r["chrom"]][r["b"]]["annotated"] = r["n"]
    return {"bands": bands, "bin_size": size,
            "bins": {c: sorted(v.values(), key=lambda x: x["start"]) for c, v in bins.items()}}


@app.get("/api/region")
def region(chrom: str, start: int = 1, end: int = 300_000_000, include_artifacts: bool = False, limit: int = 5000):
    con = db()
    genes = rows(con.execute("SELECT * FROM genes WHERE chrom=? AND end>=? AND start<=? ORDER BY start", (chrom, start, end)))
    fam = present(con)
    vs = rows(con.execute(f"""SELECT * FROM variants WHERE chrom=? AND pos BETWEEN ? AND ?
                               AND ({any_carrier(fam)} OR eoad_gene IS NOT NULL)
                               ORDER BY pos LIMIT ?""", (chrom, start, end, limit)))
    if not include_artifacts:
        vs = [v for v in vs if not all(v[f"{s}_qc"] in (None, "artefato provável") for s in fam)
              or v["eoad_gene"]]
    gene_counts: dict[str, int] = {}
    for v in vs:
        if v["gene"]:
            gene_counts[v["gene"]] = gene_counts.get(v["gene"], 0) + 1
    for g in genes:
        g["n_variants"] = gene_counts.get(g["symbol"], 0)
    return {"chrom": chrom, "start": start, "end": end, "genes": genes, "variants": [with_links(v) for v in vs]}


# ---------------------------------------------------------------------------
# Variantes
# ---------------------------------------------------------------------------
@app.get("/api/variants")
def variants(
    classes: str | None = None, gene: str | None = None, q: str | None = None, chrom: str | None = None,
    carrier: Literal["any", "pai", "mae", "filho", "both", "all"] = "any", include_artifacts: bool = False,
    rare: bool | None = None, eoad: bool | None = None, min_stars: int = 0,
    sort: str = "severity", limit: int = Query(100, le=2000), offset: int = 0,
):
    con = db()
    where, args = ["1=1"], []
    if classes:
        cl = [c for c in classes.split(",") if c]
        where.append(f"sig_class IN ({','.join('?' * len(cl))})")
        args += cl
    if gene:
        where.append("(gene = ? OR ',' || genes || ',' LIKE ?)")
        args += [gene.upper(), f"%,{gene.upper()},%"]
    if chrom:
        where.append("chrom = ?")
        args.append(chrom)
    if q:
        q = q.strip()
        if re.fullmatch(r"rs\d+", q, re.I):
            where.append("rsid = ?")
            args.append(q.lower())
        else:
            terms = " ".join(f'"{t}"*' for t in re.findall(r"\w+", q))
            if terms:
                where.append("id IN (SELECT rowid FROM variants_fts WHERE variants_fts MATCH ?)")
                args.append(terms)
    if rare is not None:
        where.append("rare = ?")
        args.append(int(rare))
    if eoad:
        where.append("eoad_gene IS NOT NULL")
    if min_stars:
        where.append("stars >= ?")
        args.append(min_stars)
    # any = alguém da família; both = o filho e pelo menos um genitor (variante compartilhada)
    fam = present(con)
    cc = {s: carrier_clause(s, include_artifacts) for s in fam}
    parents = [cc[s] for s in fam if s != "filho"]
    if carrier in ("pai", "mae", "filho") and carrier not in cc:
        raise HTTPException(404, f"Amostra '{carrier}' não foi carregada")
    where.append({"any": "(" + " OR ".join(cc.values()) + ")", "all": "1=1",
                  "both": f"({cc['filho']} AND ({' OR '.join(parents) or '0'}))"}.get(carrier) or cc[carrier])
    order = {
        "severity": """CASE sig_class WHEN 'pathogenic' THEN 0 WHEN 'likely_pathogenic' THEN 1
                       WHEN 'conflicting_pathogenic' THEN 2 WHEN 'risk_factor' THEN 3 WHEN 'drug_response' THEN 4
                       ELSE 5 END, stars DESC, chrom, pos""",
        "position": "CASE WHEN chrom GLOB '[0-9]*' THEN CAST(chrom AS INT) ELSE 100 END, chrom, pos",
        "gene": "gene, pos",
        "stars": "stars DESC, gene",
    }.get(sort, "id")
    w = " AND ".join(where)
    total = con.execute(f"SELECT COUNT(*) FROM variants WHERE {w}", args).fetchone()[0]
    items = rows(con.execute(f"SELECT * FROM variants WHERE {w} ORDER BY {order} LIMIT ? OFFSET ?", args + [limit, offset]))
    return {"total": total, "items": [with_links(v) for v in items]}


@app.get("/api/variant/{vid}")
def variant(vid: int):
    con = db()
    v = con.execute("SELECT * FROM variants WHERE id=?", (vid,)).fetchone()
    if not v:
        raise HTTPException(404)
    v = with_links(dict(v))
    if v["rsid"]:
        v["pgx"] = rows(con.execute("SELECT * FROM pgx WHERE rsid=? ORDER BY level", (v["rsid"],)))
        v["metabolism"] = rows(con.execute("SELECT * FROM panel_markers WHERE rsid=?", (v["rsid"],)))
    v["same_site"] = rows(con.execute("SELECT id, ref, alt, clnsig FROM variants WHERE chrom=? AND pos=? AND id!=?",
                                      (v["chrom"], v["pos"], vid)))
    return v


@app.get("/api/snp/{rsid}")
def snp(rsid: str):
    """Consulta livre de qualquer rsID nos genótipos brutos (mesmo sem anotação clínica)."""
    con = db()
    rsid = rsid.lower()
    gts = rows(con.execute("SELECT sample, probe, chrom, pos, gt FROM genotypes WHERE rsid=?", (rsid,)))
    if not gts:
        raise HTTPException(404, f"{rsid} não está em nenhum dos chips")
    vs = rows(con.execute("SELECT * FROM variants WHERE rsid=?", (rsid,)))
    gene = vs[0]["gene"] if vs else None
    if not gene:
        c, p = gts[0]["chrom"], gts[0]["pos"]
        g = con.execute("SELECT symbol FROM genes WHERE chrom=? AND start<=? AND end>=? ORDER BY end-start LIMIT 1",
                        (c, p, p)).fetchone()
        gene = g["symbol"] if g else None
    return {"rsid": rsid, "gene": gene, "genotypes": gts, "variants": [with_links(v) for v in vs],
            "pgx": rows(con.execute("SELECT * FROM pgx WHERE rsid=?", (rsid,))),
            "metabolism": rows(con.execute("SELECT * FROM panel_markers WHERE rsid=?", (rsid,))),
            "links": links(rsid, gene)}


# ---------------------------------------------------------------------------
# Painéis
# ---------------------------------------------------------------------------
@app.get("/api/eoad")
def eoad():
    con = db()
    r = report(con, "eoad")
    ids = sorted({i for g in r.get("genes", {}).values() for i in g.get("annotated", [])})
    vs = rows(con.execute(f"SELECT * FROM variants WHERE id IN ({','.join('?' * len(ids))}) ORDER BY chrom,pos", ids)) if ids else []
    r["variants"] = [with_links(v) for v in vs]
    return r


@app.get("/api/pgx")
def pgx(levels: str = "1A,1B,2A,2B", q: str | None = None, gene: str | None = None):
    con = db()
    lv = [x for x in levels.split(",") if x]
    where, args = [f"level IN ({','.join('?' * len(lv))})"], list(lv)
    if gene:
        where.append("gene LIKE ?")
        args.append(f"%{gene.upper()}%")
    if q:
        where.append("(drugs LIKE ? OR phenotypes LIKE ? OR gene LIKE ? OR rsid = ?)")
        args += [f"%{q}%"] * 3 + [q.lower()]
    items = rows(con.execute(f"SELECT * FROM pgx WHERE {' AND '.join(where)} ORDER BY level, gene, drugs", args))
    for it in items:
        it["links"] = links(it["rsid"], it["gene"].split(";")[0] if it["gene"] else None)
    return {"total": len(items), "items": items}


@app.get("/api/metabolism")
def metabolism():
    con = db()
    items = rows(con.execute("SELECT * FROM metabolism"))
    for it in items:
        it["interp"] = json.loads(it["interp"])
        it["links"] = links(it["rsid"], it["gene"].split("/")[0])
    return {"items": items}


# ---------------------------------------------------------------------------
# Painéis definidos em panels/*.yaml (metabolismo, características, ACMG SF, portador…)
# ---------------------------------------------------------------------------
@app.get("/api/panels")
def panels_list():
    con = db()
    return rows(con.execute("SELECT * FROM panels ORDER BY ord, id"))


@app.get("/api/panels/{pid}")
def panel_detail(pid: str):
    con = db()
    meta = con.execute("SELECT * FROM panels WHERE id=?", (pid,)).fetchone()
    if not meta:
        raise HTTPException(404, f"Painel '{pid}' não existe")
    out = dict(meta)
    out["family"] = present(con)
    if out["kind"] == "markers":
        items = rows(con.execute("SELECT * FROM panel_markers WHERE panel=? ORDER BY rowid", (pid,)))
        for it in items:
            it["interp"] = json.loads(it["interp"])
            it["links"] = links(it["rsid"], it["gene"].split("/")[0].split(" ")[0])
            if it["source_url"]:
                it["links"] = {it["source_label"] or "Fonte": it["source_url"], **it["links"]}
    else:
        items = rows(con.execute("SELECT * FROM panel_genes WHERE panel=? ORDER BY rowid", (pid,)))
        for it in items:
            for s in FAMILY:
                it[f"{s}_calls"] = json.loads(it[f"{s}_calls"]) if it.get(f"{s}_calls") else []
            it["links"] = {"ClinVar (gene)": f"https://www.ncbi.nlm.nih.gov/clinvar/?term={it['gene']}%5Bgene%5D",
                           **links(None, it["refseq_symbol"] or it["gene"])}
    out["items"] = items
    return out


@app.get("/api/inheritance")
def inheritance(include_artifacts: bool = False):
    con = db()
    qc = report(con, "inheritance_qc")
    fam = present(con)
    art = "" if include_artifacts else \
        "".join(f"AND COALESCE({s}_qc,'') != 'artefato provável' " for s in fam)
    by_origin = rows(con.execute(f"""SELECT inheritance, COUNT(*) n FROM variants
        WHERE {any_carrier(fam)} AND sig_class IN ({','.join('?' * len(RELEVANT))}) {art}
        GROUP BY inheritance ORDER BY n DESC""", RELEVANT))
    items = rows(con.execute(f"""SELECT * FROM variants
        WHERE {any_carrier(fam)} AND sig_class IN ({','.join('?' * len(RELEVANT))}) {art}
        ORDER BY CASE WHEN chrom GLOB '[0-9]*' THEN CAST(chrom AS INT) ELSE 100 END, pos""", RELEVANT))
    return {"family": fam, "qc": qc, "by_origin": by_origin, "items": [with_links(v) for v in items]}


@app.get("/api/genes/search")
def gene_search(q: str, limit: int = 20):
    con = db()
    return rows(con.execute("SELECT * FROM genes WHERE symbol LIKE ? ORDER BY length(symbol), symbol LIMIT ?",
                            (q.upper() + "%", limit)))


# ---------------------------------------------------------------------------
# LLM local
# ---------------------------------------------------------------------------
class ExplainReq(BaseModel):
    variant_id: int | None = None
    rsid: str | None = None
    model: str | None = None


class ChatReq(BaseModel):
    question: str
    history: list[dict] = []
    model: str | None = None


@app.get("/api/llm/status")
async def llm_status():
    return await llm.status()


def variant_payload(con, v: dict) -> dict:
    p = {
        "Gene": v.get("gene"), "RSID": v.get("rsid"), "Posição (GRCh37)": f"chr{v['chrom']}:{v['pos']}",
        "Alelos ClinVar": f"{v.get('ref')}>{v.get('alt')}", "HGVS": v.get("hgvs"),
        **{k: val for s in present(con) for k, val in (
            (f"Genótipo {LABELS[s]}", v.get(f"{s}_gt")), (f"Cópias do alelo ALT ({LABELS[s]})", v.get(f"{s}_dosage")),
            (f"QC {LABELS[s]}", v.get(f"{s}_qc")))},
        "Herança do alelo no filho": v.get("inheritance"),
        "Anotação ClinVar": v.get("clnsig"), "Revisão ClinVar (estrelas 0-4)": v.get("stars"),
        "Condições": v.get("conditions"), "Descrição de impacto (consequência)": v.get("consequence"),
        "Tipo": v.get("variant_type"), "Frequência populacional (ExAC/1000G)": v.get("af_exac") or v.get("af_tgp"),
        "Notas de QC": v.get("qc_note"),
    }
    if v.get("rsid"):
        cols = ", ".join(f"{s}_text" for s in present(con))
        pg = rows(con.execute(f"SELECT drugs, level, category, {cols} FROM pgx WHERE rsid=? "
                              "AND level IN ('1A','1B','2A','2B') LIMIT 5", (v["rsid"],)))
        if pg:
            p["PharmGKB"] = pg
    return {k: val for k, val in p.items() if val not in (None, "", [])}


@app.post("/api/llm/explain")
async def llm_explain(req: ExplainReq):
    con = db()
    if req.variant_id:
        r = con.execute("SELECT * FROM variants WHERE id=?", (req.variant_id,)).fetchone()
        if not r:
            raise HTTPException(404)
        payload = variant_payload(con, dict(r))
    elif req.rsid:
        s = snp(req.rsid)
        if s["variants"]:
            payload = variant_payload(con, s["variants"][0])
        else:
            gts = {g["sample"]: g["gt"] for g in s["genotypes"]}
            fam = present(con)
            payload = {"Gene": s["gene"], "RSID": s["rsid"], **{f"Genótipo {LABELS[x]}": gts.get(x) for x in fam},
                       "Anotação ClinVar": "sem anotação clínica relevante",
                       "PharmGKB": [{k: p[k] for k in ("drugs", "level", *(f"{x}_text" for x in fam))} for p in s["pgx"][:5]]}
    else:
        raise HTTPException(400, "Informe variant_id ou rsid")
    return StreamingResponse(llm.chat_stream(llm.variant_messages(payload), req.model),
                             media_type="text/plain; charset=utf-8")


TOPICS = {
    "eoad": r"alzheimer|demên|demen|psen|app\b|apoe|neuro|cogni|memória",
    "pgx": r"fármac|farmac|remédio|medica|droga|drug|dose|cyp|warfarin|estatin|clopidogrel",
    "metab": r"metabol|nutri|dieta|cafe|cafeína|folato|mthfr|lactose|vitamina|ferro|álcool|alcool|colesterol|lipíd|diabet|peso",
    "risk": r"patogên|patogen|risco|doença|doenca|mutaç|mutac|portador|grave|preocup",
    "inherit": r"herd|herança|heran|transmit|pai|filho|mãe|materna|paterna",
    "traits": r"característ|traço|olho|cabelo|ruiv|loir|pele|sarda|cerúmen|cera do ouvido|amarg|paladar|músculo|"
              r"atleta|altura|duffy",
    "genes": r"acmg|acionáve|achado secundário|portador|recessiv|casal|câncer heredit|cancer heredit|lynch|brca|"
             r"cardiomiopatia|triagem",
}


def compact(v: dict, fam: list[str]) -> str:
    gts = " / ".join(f"{LABELS[s]} {v.get(f'{s}_gt')} [{v.get(f'{s}_qc') or '-'}]" for s in fam)
    return (f"- {v.get('gene') or '?'} {v.get('rsid') or ''} chr{v['chrom']}:{v['pos']} {v.get('ref')}>{v.get('alt')} | "
            f"ClinVar: {v.get('clnsig')} ({v.get('stars')}★) | {(v.get('conditions') or '')[:120]} | "
            f"{gts} | herança: {v.get('inheritance')}")


def per_sample(row: dict, fam: list[str], fmt) -> str:
    """Junta um texto por amostra: 'Pai …: … | Mãe …: … | Filho …: …'."""
    return " | ".join(f"{LABELS[s]} {fmt(s)}" for s in fam)


def build_context(con, question: str) -> tuple[str, list[str]]:
    parts, sources = [], []
    fam = present(con)
    ql = question.lower()
    rsids = sorted(set(re.findall(r"rs\d+", ql)))
    for rs in rsids[:10]:
        try:
            s = snp(rs)
        except HTTPException:
            parts.append(f"{rs}: não genotipado em nenhum dos chips.")
            continue
        gts = ", ".join(f"{g['sample']}={g['gt']}" for g in s["genotypes"])
        parts.append(f"{rs} (gene {s['gene']}): {gts}")
        parts += [compact(v, fam) for v in s["variants"]]
        parts += [f"  PharmGKB {p['level']} {p['drugs']}: " + per_sample(p, fam, lambda x, p=p: f": {p[f'{x}_text']}")
                  for p in s["pgx"][:3]]
        sources.append(rs)
    tokens = {t for t in re.findall(r"\b[A-Za-z][A-Za-z0-9-]{1,9}\b", question) if t.upper() == t or len(t) >= 3}
    genes = [r["symbol"] for t in tokens for r in con.execute("SELECT symbol FROM genes WHERE symbol=?", (t.upper(),))]
    genes = [g for g in genes if g not in ("PAI", "DNA", "RNA", "THE", "AND")][:6]
    for g in genes:
        vs = rows(con.execute(f"SELECT * FROM variants WHERE gene=? AND ({any_carrier(fam)} OR eoad_gene IS NOT NULL) "
                              "ORDER BY stars DESC LIMIT 25", (g,)))
        parts.append(f"## Gene {g}: {len(vs)} variantes anotadas com alelo presente")
        parts += [compact(v, fam) for v in vs]
        for p in rows(con.execute("SELECT * FROM pgx WHERE gene LIKE ? AND level IN ('1A','1B','2A') LIMIT 8", (f"%{g}%",))):
            parts.append(f"  PharmGKB {p['level']} {p['rsid']} {p['drugs']}: "
                         + per_sample(p, fam, lambda x, p=p: f"{p[f'{x}_gt']}: {p[f'{x}_text']}"))
        for m in rows(con.execute("SELECT * FROM metabolism WHERE gene LIKE ?", (f"%{g}%",))):
            parts.append(f"  {m['name']} {m['rsid']}: " + per_sample(m, fam, lambda x, m=m: f"{m[f'{x}_gt']} — {m[f'{x}_text']}"))
        sources.append(g)
    if re.search(TOPICS["eoad"], ql):
        e = report(con, "eoad")
        parts.append("## Auditoria EOAD/APOE")
        for s in fam:
            a = e["apoe"][s]
            parts.append(f"APOE {s}: rs429358={a['rs429358']} rs7412={a['rs7412']} → {a['genotype']} ({a['status']})")
        parts.append("Transmissão APOE: " + e["apoe"]["transmission"])
        for g, d in e["genes"].items():
            parts.append(f"{g}: sondas no gene " + " ".join(f"{s}={len(d['probes'][s])}" for s in fam)
                         + f"; ClinVar P/LP conhecidas={d['clinvar_plp']}, cobertas "
                         + " ".join(f"{s}={d['clinvar_plp_covered'][s]}" for s in fam)
                         + "; portadores P/LP: " + " ".join(f"{s}={d['carriers'][s] or 'nenhum'}" for s in fam))
        parts.append("Variante patogênica em 2+ membros da família: "
                     + (json.dumps(e["shared_pathogenic_het"], ensure_ascii=False) if e["shared_pathogenic_het"] else "nenhuma"))
        parts.append(e["disclaimer"])
        sources.append("EOAD")
    if re.search(TOPICS["pgx"], ql) and not genes:
        parts.append("## Farmacogenômica (PharmGKB nível 1A/1B)")
        for p in rows(con.execute("SELECT * FROM pgx WHERE level IN ('1A','1B') ORDER BY gene LIMIT 40")):
            parts.append(f"- {p['gene']} {p['rsid']} ({p['drugs']}): "
                         + per_sample(p, fam, lambda x, p=p: f"{p[f'{x}_gt']}: {(p[f'{x}_text'] or '')[:160]}"))
        sources.append("PharmGKB")
    if re.search(TOPICS["metab"], ql) and not genes:
        parts.append("## Painel de metabolismo")
        for m in rows(con.execute("SELECT * FROM metabolism")):
            parts.append(f"- {m['name']} ({m['gene']} {m['rsid']}): "
                         + per_sample(m, fam, lambda x, m=m: f"{m[f'{x}_gt']} — {m[f'{x}_text']}"))
        sources.append("Metabolismo")
    if re.search(TOPICS["traits"], ql):
        parts.append("## Painel de características (SNP isolado = tendência, não certeza)")
        for m in rows(con.execute("SELECT * FROM panel_markers WHERE panel='caracteristicas' ORDER BY rowid")):
            parts.append(f"- {m['name']} ({m['gene']} {m['rsid']}, evidência {m['evidence']}; {m['trait']}): "
                         + per_sample(m, fam, lambda x, m=m: f"{m[f'{x}_gt']} — {m[f'{x}_text']}"))
        sources.append("Características")
    if re.search(TOPICS["genes"], ql):
        for pnl in rows(con.execute("SELECT id, title, disclaimer FROM panels WHERE kind='genes' ORDER BY ord")):
            g = rows(con.execute("SELECT * FROM panel_genes WHERE panel=?", (pnl["id"],)))
            hits = [x for x in g if any(x.get(f"{s}_level") in ("achado", "portador") for s in fam)]
            blind = sum(1 for x in g if all((x.get(f"{s}_probes_cds") or 0) == 0 for s in fam))
            parts.append(f"## {pnl['title']}: {len(g)} genes; {blind} sem nenhuma sonda em região codificante. {pnl['disclaimer']}")
            for x in hits:
                parts.append(f"- {x['gene']} ({x['condition']}, {x['inheritance']}): "
                             + per_sample(x, fam, lambda s, x=x: f"{x[f'{s}_level']} — {x[f'{s}_status']}")
                             + (f" | {x['family_note']}" if x["family_note"] else ""))
            if not hits:
                parts.append("- Nenhuma variante P/LP fora de artefatos nos genes deste painel.")
            sources.append(pnl["id"])
    if re.search(TOPICS["risk"], ql) or not parts:
        parts.append("## Variantes de maior relevância com alelo presente (excluindo artefatos)")
        ok = " OR ".join(f"({s}_dosage>0 AND {s}_qc!='artefato provável')" for s in fam)
        for v in rows(con.execute(f"""SELECT * FROM variants WHERE ({ok})
                AND sig_class IN ('pathogenic','likely_pathogenic','risk_factor','conflicting_pathogenic','protective')
                ORDER BY CASE sig_class WHEN 'pathogenic' THEN 0 WHEN 'likely_pathogenic' THEN 1 ELSE 2 END, stars DESC LIMIT 40""")):
            parts.append(compact(v, fam))
        sources.append("ClinVar")
    if re.search(TOPICS["inherit"], ql):
        qc = report(con, "inheritance_qc")
        parts.append("## QC de herança")
        for p, d in qc.get("duos", {}).items():
            parts.append(f"{LABELS[p]}→Filho: {d['autosomal_compared']} SNPs autossômicos comparados; inconsistência "
                         f"mendeliana {d['mendelian_error_rate']:.3%}; Y idêntico {d['y_match']}/{d['y_compared']}; "
                         f"X do filho presente no genitor {d['x_match']}/{d['x_compared']}; MT {d['mt_match']}/{d['mt_compared']}.")
        if qc.get("trio"):
            t = qc["trio"]
            parts.append(f"Trio pai+mãe+filho: {t['trio_compared']} SNPs; erro mendeliano {t['trio_error_rate']:.3%}; "
                         f"{t['phased_rate']:.1%} dos heterozigotos do filho com origem resolvida.")
        else:
            parts.append("Só um genitor foi genotipado: em locos onde genitor e filho são heterozigotos a origem é ambígua.")
        parts.append(qc["note"])
        sources.append("Herança")
    ctx = "\n".join(parts)
    return ctx[:24000], sources


@app.post("/api/llm/chat")
async def llm_chat(req: ChatReq):
    con = db()
    ctx, sources = build_context(con, req.question)
    return StreamingResponse(llm.chat_stream(llm.chat_messages(req.question, ctx, req.history), req.model),
                             media_type="text/plain; charset=utf-8",
                             headers={"X-Context-Sources": ",".join(sources)})


@app.get("/api/llm/context")
def llm_context(q: str):
    ctx, sources = build_context(db(), q)
    return {"sources": sources, "context": ctx}


# ---------------------------------------------------------------------------
# Frontend compilado (opcional): py -m uvicorn ... e abrir http://127.0.0.1:8000
# ---------------------------------------------------------------------------
if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        f = DIST / path
        return FileResponse(f if path and f.is_file() else DIST / "index.html")
