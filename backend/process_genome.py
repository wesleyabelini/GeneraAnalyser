"""
process_genome.py — pipeline local de ingestão, anotação e auditoria.

Entrada : gen/me.csv (filho) + gen/father.csv (pai) e/ou gen/mother.csv (mãe)   (RSID,CHROMOSOME,POSITION,RESULT; GRCh37)
          O filho é o probando; cada genitor é opcional. Com os três (trio) a origem de cada alelo é resolvida.
Refs    : data/refs/*  (baixadas por download_refs.py — dados públicos)
Saída   : data/genome.db  (SQLite)

Etapas
  1. Parser dos dois CSVs (sem perda de posição/alelos; normalização de IDs)
  2. Cruzamento com ClinVar GRCh37 (por posição+alelos e por rsID)
  3. Auditoria EOAD (PSEN1, APP, PSEN2, APOE): cobertura, heterozigose
     patogênica compartilhada e mapa de pontos cegos exônicos
  4. Comparador hereditário Pai/Mãe→Filho (variante a variante + QC genômico de duplas e do trio)
  5. Farmacogenômica (PharmGKB/ClinPGx) e painel de metabolismo

100% offline: nenhum dado pessoal é enviado para fora da máquina.

Uso:
    py backend/process_genome.py [--father gen/father.csv] [--mother gen/mother.csv] [--me gen/me.csv] [--db data/genome.db]
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import re
import sqlite3
import sys
import time
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from panel_defs import load_panels  # noqa: E402
from panels import APOE_HAPLOTYPES, APOE_SNPS, EOAD_GENES, RELEVANT_CLASSES  # noqa: E402
from i18n import RUNTIME, T, en_of, tfmt, tjoin, tr  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
REFS = ROOT / "data" / "refs"
DB_PATH = ROOT / "data" / "genome.db"
SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"

# Família: o filho é o probando; pai e mãe são opcionais (cada um entra se o CSV existir).
FAMILY = ("pai", "mae", "filho")
PARENTS = ("pai", "mae")
LABELS = {"pai": "Pai", "mae": "Mãe", "filho": "Filho"}
OF = {"pai": "do pai", "mae": "da mãe", "filho": "do filho"}
# Textos para pessoas são bilíngues (i18n.tr); os ids e valores-chave continuam em português.
LABELS_EN = {"pai": "Father", "mae": "Mother", "filho": "Child"}
OF_EN = {"pai": "from the father", "mae": "from the mother", "filho": "of the child"}
# Nomes dos arquivos de entrada em gen/ e das opções de linha de comando (em inglês).
INPUT_NAMES = {"pai": "father", "mae": "mother", "filho": "me"}
CHROMS = [str(i) for i in range(1, 23)] + ["X", "Y", "MT"]
COMP = str.maketrans("ACGT", "TGCA")
SNV_LETTERS = set("ACGT")
INDEL_LETTERS = set("ID")
RS_RE = re.compile(r"(rs\d+)$")


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


# ===========================================================================
# 1. PARSER
# ===========================================================================
def norm_chrom(c: str) -> str:
    c = c.strip().upper().removeprefix("CHR")
    return {"M": "MT", "23": "X", "24": "Y", "25": "X", "26": "MT", "XY": "X"}.get(c, c)


def norm_rsid(raw: str) -> str | None:
    """rs123 / ilmnseq_rs123 / seq_rs123 -> rs123 ; Affx-..., 1:123 -> None."""
    m = RS_RE.search(raw.strip())
    return m.group(1) if m else None


def gt_kind(gt: str) -> str:
    if not gt or gt == "--" or "-" in gt:
        return "nocall"
    s = set(gt)
    if s <= SNV_LETTERS:
        return "snv"
    if s <= INDEL_LETTERS:
        return "indel"
    return "other"


class Sample:
    """Genótipos de uma pessoa, indexados por posição e por rsID."""

    def __init__(self, name: str, path: Path):
        self.name = name
        self.path = path
        self.rows: list[tuple[str, str | None, str, int, str]] = []  # probe, rsid, chrom, pos, gt
        self.by_pos: dict[tuple[str, int], list[int]] = defaultdict(list)
        self.by_rs: dict[str, list[int]] = defaultdict(list)
        self.stats: dict = {}

    def load(self) -> "Sample":
        n_dup_conflict = 0
        with open(self.path, newline="", encoding="utf-8-sig") as f:
            reader = csv.reader(f)
            header = [h.strip().upper() for h in next(reader)]
            ix = {h: header.index(h) for h in ("RSID", "CHROMOSOME", "POSITION", "RESULT")}
            for row in reader:
                if not row:
                    continue
                probe = row[ix["RSID"]].strip()
                chrom = norm_chrom(row[ix["CHROMOSOME"]])
                pos = int(row[ix["POSITION"]])  # inteiro Python: sem perda de precisão
                gt = row[ix["RESULT"]].strip().upper()
                rsid = norm_rsid(probe)
                i = len(self.rows)
                self.rows.append((probe, rsid, chrom, pos, gt))
                self.by_pos[(chrom, pos)].append(i)
                if rsid:
                    self.by_rs[rsid].append(i)
        for rs, idxs in self.by_rs.items():
            calls = {norm_gt(self.rows[i][4]) for i in idxs if gt_kind(self.rows[i][4]) != "nocall"}
            if len(calls) > 1:
                n_dup_conflict += 1
        kinds = Counter(gt_kind(r[4]) for r in self.rows)
        y_called = sum(1 for r in self.rows if r[2] == "Y" and gt_kind(r[4]) != "nocall")
        y_total = sum(1 for r in self.rows if r[2] == "Y")
        x_het = sum(1 for r in self.rows if r[2] == "X" and gt_kind(r[4]) == "snv" and len(r[4]) == 2 and r[4][0] != r[4][1])
        x_called = sum(1 for r in self.rows if r[2] == "X" and gt_kind(r[4]) == "snv")
        probes = Counter(r[0].split("-")[0] if r[0].startswith("Affx") else
                         ("ilmnseq" if r[0].startswith("ilmnseq_") else "rs" if r[0].startswith("rs") else "outro")
                         for r in self.rows)
        chip = "Affymetrix/Axiom (IDs Affx-)" if probes.get("Affx") else (
            "Illumina (IDs ilmnseq_)" if probes.get("ilmnseq") else tr("desconhecido", "unknown"))
        self.stats = dict(
            n_rows=len(self.rows),
            n_called=len(self.rows) - kinds["nocall"],
            n_nocall=kinds["nocall"],
            n_snv=kinds["snv"],
            n_indel=kinds["indel"],
            n_rsid=len(self.by_rs),
            n_dup_rsid=sum(1 for v in self.by_rs.values() if len(v) > 1),
            n_dup_conflict=n_dup_conflict,
            call_rate=round(1 - kinds["nocall"] / max(1, len(self.rows)), 4),
            sex=("M" if y_total and y_called / y_total > 0.5 and (x_het / max(1, x_called)) < 0.02 else "F"),
            chip=chip,
        )
        return self

    # -- acesso -------------------------------------------------------------
    def _pick(self, idxs: list[int], want: str) -> int | None:
        best = None
        for i in idxs:
            k = gt_kind(self.rows[i][4])
            if k == want:
                return i
            if best is None:
                best = i
        return best if want == "any" else None

    def lookup(self, chrom: str, pos: int, rsid: str | None, kind: str) -> tuple | None:
        """Busca o genótipo: primeiro por rsID, depois por posição. kind = snv|indel."""
        cand = []
        if rsid and rsid in self.by_rs:
            cand = self.by_rs[rsid]
            i = self._pick(cand, kind)
            if i is not None:
                return self.rows[i]
        if (chrom, pos) in self.by_pos:
            i = self._pick(self.by_pos[(chrom, pos)], kind)
            if i is not None:
                return self.rows[i]
        # existe a sonda, mas sem chamada -> devolve o no-call
        for i in cand or self.by_pos.get((chrom, pos), []):
            if gt_kind(self.rows[i][4]) == "nocall":
                return self.rows[i]
        return None


def norm_gt(gt: str) -> str:
    """Ordena alelos (GA -> AG) preservando hemizigotos e indels."""
    if not gt or gt == "--":
        return "--"
    return "".join(sorted(gt))


# ===========================================================================
# 2. REFERÊNCIAS: genes/exons (RefSeq hg19), cytoBand, ClinVar
# ===========================================================================
def load_refseq() -> tuple[dict, dict]:
    """Retorna (genes, transcripts). genes[symbol] = {chrom,start,end,strand}."""
    genes: dict[str, dict] = {}
    tx: dict[str, list[dict]] = defaultdict(list)
    with gzip.open(REFS / "ncbiRefSeqCurated_hg19.txt.gz", "rt") as f:
        for line in f:
            p = line.rstrip("\n").split("\t")
            name, chrom, strand = p[1], p[2], p[3]
            if "_" in chrom:
                continue  # haplótipos alternativos
            chrom = norm_chrom(chrom)
            tx_start, tx_end, cds_start, cds_end = int(p[4]), int(p[5]), int(p[6]), int(p[7])
            starts = [int(x) for x in p[9].rstrip(",").split(",")]
            ends = [int(x) for x in p[10].rstrip(",").split(",")]
            sym = p[12]
            g = genes.get(sym)
            if g is None:
                genes[sym] = dict(symbol=sym, chrom=chrom, start=tx_start + 1, end=tx_end, strand=strand)
            elif g["chrom"] == chrom:
                g["start"] = min(g["start"], tx_start + 1)
                g["end"] = max(g["end"], tx_end)
            tx[sym].append(dict(name=name, chrom=chrom, strand=strand, cds_start=cds_start + 1, cds_end=cds_end,
                                exons=[(s + 1, e) for s, e in zip(starts, ends)]))  # 1-based fechado
    return genes, tx


def canonical_coding_exons(tx_list: list[dict], prefer: str) -> tuple[str, list[dict]]:
    """Exons codificantes (interseção com CDS) do transcrito canônico, numerados no sentido do gene."""
    chosen = None
    for t in tx_list:
        if t["name"].split(".")[0] == prefer:
            chosen = t
            break
    if chosen is None:  # fallback: maior CDS
        chosen = max(tx_list, key=lambda t: t["cds_end"] - t["cds_start"])
    exons = chosen["exons"]
    order = list(range(len(exons))) if chosen["strand"] == "+" else list(range(len(exons)))[::-1]
    out = []
    for n, i in enumerate(order, start=1):
        s, e = exons[i]
        cs, ce = max(s, chosen["cds_start"]), min(e, chosen["cds_end"])
        out.append(dict(exon=n, start=s, end=e, cds_start=cs if cs <= ce else None, cds_end=ce if cs <= ce else None,
                        coding_bp=max(0, ce - cs + 1)))
    return chosen["name"], out


def load_cytobands() -> list[tuple]:
    out = []
    with gzip.open(REFS / "cytoBand_hg19.txt.gz", "rt") as f:
        for line in f:
            c, s, e, name, stain = line.rstrip("\n").split("\t")
            if "_" in c:
                continue
            out.append((norm_chrom(c), int(s) + 1, int(e), name, stain))
    return out


def parse_info(info: str) -> dict:
    d = {}
    for kv in info.split(";"):
        k, _, v = kv.partition("=")
        d[k] = v
    return d


def classify(clnsig: str, clnsigconf: str = "") -> tuple[str, list[str]]:
    toks = [t for t in re.split(r"[|/,]", clnsig) if t]
    tl = [t.lower() for t in toks]
    cls = set()
    for t in tl:
        if t == "pathogenic":
            cls.add("pathogenic")
        elif t == "likely_pathogenic":
            cls.add("likely_pathogenic")
        elif t in ("risk_factor", "likely_risk_allele", "established_risk_allele", "uncertain_risk_allele",
                   "pathogenic,_low_penetrance", "likely_pathogenic,_low_penetrance") or "low_penetrance" in t:
            cls.add("risk_factor")
        elif t == "drug_response":
            cls.add("drug_response")
        elif t == "protective":
            cls.add("protective")
        elif t in ("association", "affects"):
            cls.add("association")
        elif t.startswith("conflicting"):
            cls.add("conflicting_pathogenic" if "pathogenic_" in clnsigconf.lower() else "conflicting")
        elif t == "uncertain_significance":
            cls.add("vus")
        elif "benign" in t:
            cls.add("benign")
    order = ["pathogenic", "likely_pathogenic", "risk_factor", "drug_response", "conflicting_pathogenic",
             "protective", "association", "conflicting", "vus", "benign"]
    for o in order:
        if o in cls:
            return o, sorted(cls, key=order.index)
    return "other", []


REVIEW_STARS = {
    "practice_guideline": 4,
    "reviewed_by_expert_panel": 3,
    "criteria_provided,_multiple_submitters,_no_conflicts": 2,
    "criteria_provided,_conflicting_classifications": 1,
    "criteria_provided,_conflicting_interpretations": 1,
    "criteria_provided,_single_submitter": 1,
}


def in_eoad(chrom: str, pos: int) -> str | None:
    for g, d in EOAD_GENES.items():
        if chrom == d["chrom"] and d["start"] <= pos <= d["end"]:
            return g
    return None


def scan_clinvar(samples: dict[str, Sample], audit_genes: frozenset = frozenset()) -> tuple[list[dict], list[dict], dict]:
    """Stream do VCF do ClinVar.

    Retorna (registros que batem com algum chip, todos os registros EOAD,
    {gene: registros P/LP} dos genes dos painéis — inclusive os que o chip não cobre).
    """
    positions = set()
    rsids = set()
    for s in samples.values():
        positions.update(s.by_pos.keys())
        rsids.update(s.by_rs.keys())
    matched, eoad_all = [], []
    panel_plp: dict[str, list[dict]] = defaultdict(list)
    n = 0
    with gzip.open(REFS / "clinvar_GRCh37.vcf.gz", "rt") as f:
        for line in f:
            if line[0] == "#":
                continue
            n += 1
            p = line.split("\t", 8)
            chrom, pos, vid, ref, alt = norm_chrom(p[0]), int(p[1]), p[2], p[3], p[4]
            if alt == "." or chrom not in CHROMS:
                continue
            rs = None
            ri = p[7].find("RS=")
            if ri >= 0:
                rs = "rs" + p[7][ri + 3:].split(";", 1)[0].split("|")[0].strip()
            eoad_gene = in_eoad(chrom, pos)
            hit = (chrom, pos) in positions or (rs is not None and rs in rsids)
            in_panel = False
            if audit_genes and "athogenic" in p[7]:  # filtro rápido antes de interpretar o INFO inteiro
                gi = p[7].find("GENEINFO=")
                if gi >= 0:
                    in_panel = any(x.split(":")[0] in audit_genes for x in p[7][gi + 9:].split(";", 1)[0].split("|"))
            if not hit and not eoad_gene and not in_panel:
                continue
            info = parse_info(p[7].rstrip("\n"))
            cls, all_cls = classify(info.get("CLNSIG", ""), info.get("CLNSIGCONF", ""))
            genes = [g.split(":")[0] for g in info.get("GENEINFO", "").split("|") if g]
            mc = info.get("MC", "")
            rec = dict(
                chrom=chrom, pos=pos, clinvar_id=int(vid), allele_id=int(info.get("ALLELEID", 0) or 0),
                rsid=rs, ref=ref, alt=alt,
                gene=genes[0] if genes else None, genes=",".join(genes),
                clnsig=info.get("CLNSIG", "").replace("_", " "),
                clnsigconf=info.get("CLNSIGCONF", "").replace("_", " "),
                sig_class=cls, sig_classes=",".join(all_cls),
                review_status=info.get("CLNREVSTAT", "").replace("_", " ").replace(" ,", ","),
                stars=REVIEW_STARS.get(info.get("CLNREVSTAT", ""), 0),
                conditions="; ".join(c.replace("_", " ") for c in info.get("CLNDN", "").split("|")
                                     if c and c not in ("not_provided", "not_specified")),
                consequence=",".join(sorted({m.split("|")[1] for m in mc.split(",") if "|" in m})),
                variant_type=info.get("CLNVC", "").replace("_", " "),
                hgvs=info.get("CLNHGVS", "").replace("%3D", "="),
                af_exac=float(info["AF_EXAC"]) if info.get("AF_EXAC") else None,
                af_tgp=float(info["AF_TGP"]) if info.get("AF_TGP") else None,
                eoad_gene=eoad_gene,
            )
            if eoad_gene:
                eoad_all.append(rec)
            if hit:
                matched.append(rec)
            if in_panel and cls in ("pathogenic", "likely_pathogenic"):
                for gname in genes:
                    if gname in audit_genes:
                        panel_plp[gname].append(rec)
    log(f"ClinVar: {n:,} registros lidos; {len(matched):,} batem com os chips; {len(eoad_all):,} em genes EOAD; "
        f"{sum(len(v) for v in panel_plp.values()):,} P/LP nos genes dos painéis")
    return matched, eoad_all, panel_plp


# ===========================================================================
# Genótipo vs. alelos de referência
# ===========================================================================
def allele_kind(ref: str, alt: str) -> str:
    if len(ref) == 1 and len(alt) == 1:
        return "snv"
    if len(ref) > len(alt) and alt == ref[: len(alt)]:
        return "deletion"
    if len(alt) > len(ref) and ref == alt[: len(ref)]:
        return "insertion"
    return "complex"


def dosage(gt: str, ref: str, alt: str) -> tuple[int | None, str]:
    """Número de cópias do ALT no genótipo. Retorna (dosagem, nota)."""
    k = gt_kind(gt)
    if k == "nocall":
        return None, tr("sem chamada", "no call")
    ak = allele_kind(ref, alt)
    if ak == "snv":
        if k != "snv":
            return None, tr("sonda de indel", "indel probe")
        letters = set(gt)
        if letters <= {ref, alt}:
            return gt.count(alt), ""
        comp = gt.translate(COMP)
        if set(comp) <= {ref, alt}:
            return comp.count(alt), tr("fita invertida (complementado)", "reverse strand (complemented)")
        return gt.count(alt), tr(f"alelo fora de REF/ALT ({gt} vs {ref}>{alt})", f"allele outside REF/ALT ({gt} vs {ref}>{alt})")
    if ak in ("deletion", "insertion"):
        if k != "indel":
            return None, tr("sonda SNV em locus de indel", "SNV probe at an indel locus")
        sym = "D" if ak == "deletion" else "I"
        return gt.count(sym), ""
    return None, tr("variante complexa", "complex variant")


def zygosity(gt: str, d: int | None, chrom: str, sex: str) -> str | None:
    if d is None:
        return None
    if len(gt) == 1 or (chrom in ("Y", "MT")) or (chrom == "X" and sex == "M"):
        return "hemizigoto" if d else "referência"
    return {0: "referência", 1: "heterozigoto", 2: "homozigoto"}.get(d)


def can_transmit(d: int | None, hemizygous: bool = False) -> set[int]:
    """Quantas cópias do ALT um genitor pode passar ao filho (0 e/ou 1). Sem dado = qualquer uma.

    Diploide: dosagem 0 só passa 0; 2 só passa 1; 1 passa 0 ou 1 (50% cada).
    Hemizigoto (o único X do pai): passa exatamente o que tem.
    """
    if d is None:
        return {0, 1}
    if hemizygous:
        return {1} if d > 0 else {0}
    return {0: {0}, 1: {0, 1}, 2: {1}}[d]


def transmission(chrom: str, d_pai: int | None, d_filho: int | None, filho_sex: str,
                 d_mae: int | None = None, has_mae: bool = False) -> str:
    """Origem do alelo variante no filho, a partir das dosagens do ALT.

    has_mae diz se a mãe foi genotipada (mesmo sem dado neste locus); sem ela, só dá para deduzir
    o lado materno por exclusão. Com pai e mãe (trio) a origem é resolvida na maioria dos locos.
    """
    if d_filho is None:
        return tr("filho sem dado", "no data for child")
    absent = tr("ausente no filho", "absent in child")
    if chrom == "MT":  # mitocôndria: herança exclusivamente materna
        mt_diff = tr("inconsistente (MT difere da mãe)", "inconsistent (MT differs from mother)")
        if not d_filho:
            return mt_diff if d_mae else absent
        return mt_diff if d_mae == 0 else tr("materna (mitocondrial)", "maternal (mitochondrial)")
    if chrom == "X" and filho_sex == "M":  # o X de um filho XY vem sempre da mãe
        if not d_filho:
            if d_mae == 2:
                return tr("inconsistente (mãe homozigota, filho sem alelo)",
                          "inconsistent (mother homozygous, child lacks the allele)")
            return tr("mãe portadora, não transmitido", "mother is a carrier, not transmitted") if d_mae == 1 else absent
        return (tr("inconsistente (X do filho ausente na mãe)", "inconsistent (child's X allele absent in mother)")
                if d_mae == 0 else tr("materna (X hemizigoto)", "maternal (hemizygous X)"))
    if chrom == "Y":  # o Y vem sempre do pai
        if d_filho and d_pai:
            return tr("paterna (cromossomo Y)", "paternal (Y chromosome)")
        if d_filho and d_pai == 0:
            return tr("inconsistente (Y difere do pai)", "inconsistent (Y differs from father)")
        return absent

    # autossomos (e X de filha XX: o pai passa o único X dele)
    P = can_transmit(d_pai, hemizygous=chrom == "X")
    M = can_transmit(d_mae)
    from_pai = {p for p in P if d_filho - p in M}  # contribuições paternas compatíveis com o genótipo do filho
    if not from_pai:  # nenhuma combinação dos pais explica o filho: erro mendeliano
        pai_hom = tr("pai hemizigoto", "father hemizygous") if chrom == "X" else tr("pai homozigoto", "father homozygous")
        if d_filho == 0:  # culpa de quem obrigatoriamente passaria o ALT
            who = [w for w, s in ((pai_hom, P), (tr("mãe homozigota", "mother homozygous"), M)) if s == {1}]
            return tfmt(tr("inconsistente ({who}, filho sem alelo)", "inconsistent ({who}, child lacks the allele)"),
                        who=tjoin(tr(" e ", " and "), who))
        if d_filho == 2:  # culpa de quem não tem o ALT para passar
            who = [w for w, s in ((tr("pai", "father"), P), (tr("mãe", "mother"), M)) if s == {0}]
            return tfmt(tr("inconsistente (filho homozigoto, {who} sem alelo)",
                           "inconsistent (child homozygous, {who} without the allele)"), who=tjoin(tr(" e ", " and "), who))
        if P == {0} and M == {0}:
            return tr("inconsistente (alelo ausente no pai e na mãe: de novo ou erro)",
                      "inconsistent (allele absent in father and mother: de novo or error)")
        return tr("inconsistente (pai e mãe homozigotos, filho heterozigoto)",
                  "inconsistent (father and mother homozygous, child heterozygous)")
    if d_filho == 0:
        carriers = [n for n, d in (("pai", d_pai), ("mãe", d_mae)) if d == 1]
        if not carriers:
            return absent
        if len(carriers) == 2:
            return tr("pai e mãe portadores, não transmitido", "father and mother are carriers, not transmitted")
        return (tr("pai portador, não transmitido", "father is a carrier, not transmitted") if carriers == ["pai"]
                else tr("mãe portadora, não transmitido", "mother is a carrier, not transmitted"))
    if d_filho == 2:
        return tr("ambos os pais", "both parents")
    # filho heterozigoto
    if from_pai == {1}:
        return tr("paterna", "paternal")
    if from_pai == {0}:
        return tr("materna", "maternal")
    if d_pai is None:
        return tr("indeterminada (pai sem dado)", "undetermined (no data for father)")
    if has_mae and d_mae is None:
        return tr("indeterminada (mãe sem dado)", "undetermined (no data for mother)")
    return (tr("ambígua (pai, mãe e filho heterozigotos)", "ambiguous (father, mother and child heterozygous)") if has_mae
            else tr("ambígua (pai e filho heterozigotos)", "ambiguous (father and child heterozygous)"))


# ===========================================================================
# 4. QC HEREDITÁRIO GENÔMICO
# ===========================================================================
def snv_call(s: Sample, chrom: str, pos: int) -> str | None:
    """Genótipo SNV de uma amostra numa posição (None se não há sonda SNV com chamada)."""
    idxs = s.by_pos.get((chrom, pos))
    if not idxs:
        return None
    i = s._pick(idxs, "snv")
    return s.rows[i][4] if i is not None else None


def by_chrom_order(per_chrom: dict) -> dict:
    return {k: dict(v) for k, v in sorted(per_chrom.items(), key=lambda kv: CHROMS.index(kv[0]))}


def duo_qc(parent: Sample, filho: Sample) -> dict:
    """Compara um genitor com o filho em todas as posições SNV comuns aos dois chips.

    Autossomos: pai/mãe e filho devem compartilhar ≥1 alelo (IBS ≥ 1); homozigotos opostos = erro mendeliano.
    Sexuais: Y só pai→filho XY; X do filho XY deve estar na mãe; X do pai deve estar na filha XX.
    MT: só mãe→filho.
    """
    p_male, f_male = parent.stats["sex"] == "M", filho.stats["sex"] == "M"
    per_chrom: dict[str, Counter] = defaultdict(Counter)
    for (chrom, pos) in parent.by_pos:
        if (chrom, pos) not in filho.by_pos:
            continue
        gp, gf = snv_call(parent, chrom, pos), snv_call(filho, chrom, pos)
        if gp is None or gf is None:
            continue
        c = per_chrom[chrom]
        c["shared"] += 1
        sp, sf = set(gp), set(gf)
        if chrom == "Y":
            if p_male and f_male:
                c["y_compared"] += 1
                c["y_match" if sp == sf else "y_mismatch"] += 1
            continue
        if chrom == "MT":
            if not p_male:
                c["mt_compared"] += 1
                c["mt_match" if sp == sf else "mt_mismatch"] += 1
            continue
        if chrom == "X" and (f_male or p_male):
            if in_par(chrom, pos):
                continue
            if f_male and not p_male:      # mãe → filho XY: o alelo do filho tem de estar na mãe
                c["x_compared"] += 1
                c["x_match" if sf <= sp else "x_mismatch"] += 1
            elif p_male and not f_male:    # pai → filha XX: o X do pai está inteiro na filha
                c["x_compared"] += 1
                c["x_match" if sp <= sf else "x_mismatch"] += 1
            continue                       # pai → filho XY: o pai não passa X
        if len(gp) != 2 or len(gf) != 2:
            continue
        c["autosomal_compared"] += 1
        if not (sp & sf):
            if len(sp) == 1 and len(sf) == 1:
                c["opposite_homozygous"] += 1  # erro mendeliano
            else:
                c["no_shared_allele"] += 1
        else:
            c["ibs2" if norm_gt(gp) == norm_gt(gf) else "ibs1"] += 1
        if len(sf) == 2:
            c["filho_het"] += 1
            if len(sp) == 1:
                c["phase_informative"] += 1
    tot = Counter()
    for c in per_chrom.values():
        tot.update(c)
    comp = tot["autosomal_compared"] or 1
    return dict(
        parent=parent.name,
        shared_positions=tot["shared"],
        autosomal_compared=tot["autosomal_compared"],
        ibs2=tot["ibs2"], ibs1=tot["ibs1"],
        opposite_homozygous=tot["opposite_homozygous"],
        mendelian_error_rate=round((tot["opposite_homozygous"] + tot["no_shared_allele"]) / comp, 5),
        ibs0_rate=round(tot["opposite_homozygous"] / comp, 5),
        phase_informative=tot["phase_informative"],
        y_compared=tot["y_compared"], y_match=tot["y_match"],
        x_compared=tot["x_compared"], x_match=tot["x_match"],
        mt_compared=tot["mt_compared"], mt_match=tot["mt_match"],
        per_chrom=by_chrom_order(per_chrom),
    )


def trio_consistent(gp: str, gm: str, gf: str) -> bool:
    """O genótipo do filho pode ser formado por um alelo do pai + um da mãe?"""
    return any(norm_gt(a + b) == norm_gt(gf) for a in set(gp) for b in set(gm))


def trio_qc(pai: Sample, mae: Sample, filho: Sample) -> dict:
    """Erro mendeliano de trio nos autossomos e fase: de quem veio cada alelo do filho heterozigoto."""
    per_chrom: dict[str, Counter] = defaultdict(Counter)
    for (chrom, pos) in filho.by_pos:
        if chrom not in CHROMS[:22]:
            continue
        gf = snv_call(filho, chrom, pos)
        gp, gm = snv_call(pai, chrom, pos), snv_call(mae, chrom, pos)
        if not gf or not gp or not gm or len(gf) != 2 or len(gp) != 2 or len(gm) != 2:
            continue
        c = per_chrom[chrom]
        c["trio_compared"] += 1
        if not trio_consistent(gp, gm, gf):
            c["trio_errors"] += 1
            if not set(gf) <= set(gp) | set(gm):
                c["denovo_like"] += 1  # o filho tem um alelo que não existe em nenhum dos pais
            continue
        if gf[0] != gf[1]:
            c["filho_het"] += 1
            if len(set(gp)) == 1 or len(set(gm)) == 1:
                c["phased"] += 1  # pelo menos um genitor homozigoto: a origem de cada alelo é conhecida
    tot = Counter()
    for c in per_chrom.values():
        tot.update(c)
    comp = tot["trio_compared"] or 1
    return dict(
        trio_compared=tot["trio_compared"], trio_errors=tot["trio_errors"],
        trio_error_rate=round(tot["trio_errors"] / comp, 5), denovo_like=tot["denovo_like"],
        filho_het=tot["filho_het"], phased=tot["phased"],
        phased_rate=round(tot["phased"] / (tot["filho_het"] or 1), 4),
        per_chrom=by_chrom_order(per_chrom),
    )


def inheritance_qc(samples: dict[str, Sample]) -> dict:
    """QC genômico da família: uma dupla por genitor presente + o trio, se houver pai e mãe."""
    filho = samples["filho"]
    duos = {p: duo_qc(samples[p], filho) for p in PARENTS if p in samples}
    trio = trio_qc(samples["pai"], samples["mae"], filho) if len(duos) == 2 else None
    return dict(
        duos=duos, trio=trio,
        note=tr("Taxa de inconsistência mendeliana ≈ erro de genotipagem esperado (<1%) indica parentesco biológico "
                "e chips na mesma fita. Valores muito acima disso sugerem troca de amostra ou problema de dados.",
                "A Mendelian inconsistency rate close to the expected genotyping error (<1%) indicates biological "
                "relatedness and chips on the same strand. Much higher values suggest a sample swap or a data problem."),
    )


# ===========================================================================
# 3. AUDITORIA EOAD
# ===========================================================================
def eoad_audit(samples: dict[str, Sample], tx: dict, clin_eoad: list[dict], variant_rows: list[dict]) -> dict:
    report = {"genes": {}, "apoe": {}, "shared_pathogenic_het": [], "disclaimer": tr(
        "Microarranjos genotipam apenas posições pré-definidas. Ausência de variante patogênica no chip NÃO exclui "
        "mutação em PSEN1/APP/PSEN2. Variantes raras chamadas por chip têm alta taxa de falso-positivo e exigem "
        "confirmação por sequenciamento clínico (Sanger/NGS) com aconselhamento genético.",
        "Genotyping arrays only measure predefined positions. The absence of a pathogenic variant on the chip does NOT "
        "rule out a mutation in PSEN1/APP/PSEN2. Rare variants called by a chip have a high false-positive rate and "
        "require confirmation by clinical sequencing (Sanger/NGS) with genetic counseling.")}
    pathogenic_like = {"pathogenic", "likely_pathogenic", "conflicting_pathogenic", "risk_factor"}

    for gene, d in EOAD_GENES.items():
        tname, exons = canonical_coding_exons(tx[gene], d["transcript"])
        probes = {}
        for sname, s in samples.items():
            plist = []
            for (chrom, pos), idxs in s.by_pos.items():
                if chrom == d["chrom"] and d["start"] <= pos <= d["end"]:
                    for i in idxs:
                        probe, rsid, _, _, gt = s.rows[i]
                        plist.append(dict(probe=probe, rsid=rsid, pos=pos, gt=gt))
            plist.sort(key=lambda x: x["pos"])
            probes[sname] = plist

        def exon_of(pos: int) -> int | None:
            for e in exons:
                if e["start"] <= pos <= e["end"]:
                    return e["exon"]
            return None

        def cds_exon_of(pos: int) -> int | None:
            for e in exons:
                if e["cds_start"] and e["cds_start"] <= pos <= e["cds_end"]:
                    return e["exon"]
            return None

        # ClinVar P/LP no gene (independente do chip)
        clin_gene = [c for c in clin_eoad if c["eoad_gene"] == gene]
        clin_plp = [c for c in clin_gene if c["sig_class"] in pathogenic_like]
        covered_by = {}
        for sname, s in samples.items():
            cov = set()
            for c in clin_plp:
                r = s.lookup(c["chrom"], c["pos"], c["rsid"], "snv" if allele_kind(c["ref"], c["alt"]) == "snv" else "indel")
                if r is not None:
                    cov.add(c["clinvar_id"])
            covered_by[sname] = cov

        exon_rows = []
        for e in exons:
            row = dict(e)
            for sname in samples:
                row[f"probes_{sname}"] = sum(1 for p in probes[sname] if e["start"] <= p["pos"] <= e["end"])
            in_exon = [c for c in clin_plp if (e["cds_start"] or e["start"]) - 10 <= c["pos"] <= (e["cds_end"] or e["end"]) + 10]
            row["clinvar_plp"] = len(in_exon)
            for sname in samples:
                row[f"clinvar_plp_covered_{sname}"] = sum(1 for c in in_exon if c["clinvar_id"] in covered_by[sname])
            row["blind"] = {sname: row[f"probes_{sname}"] == 0 for sname in samples}
            exon_rows.append(row)

        coding_bp = sum(e["coding_bp"] for e in exons)
        gene_vars = [v for v in variant_rows if v.get("eoad_gene") == gene]
        uncovered = []
        for c in clin_plp:
            miss = [s for s in samples if c["clinvar_id"] not in covered_by[s]]
            if miss:
                uncovered.append(dict(clinvar_id=c["clinvar_id"], rsid=c["rsid"], pos=c["pos"], ref=c["ref"], alt=c["alt"],
                                      hgvs=c["hgvs"], sig=c["clnsig"], consequence=c["consequence"],
                                      exon=cds_exon_of(c["pos"]) or exon_of(c["pos"]), missing_in=miss))
        report["genes"][gene] = dict(
            chrom=d["chrom"], start=d["start"], end=d["end"], transcript=tname,
            n_exons=len(exons), coding_exons=sum(1 for e in exons if e["coding_bp"]), coding_bp=coding_bp,
            probes={s: [dict(p, exon=exon_of(p["pos"]), coding=cds_exon_of(p["pos"]) is not None) for p in probes[s]]
                    for s in samples},
            probes_in_coding={s: sum(1 for p in probes[s] if cds_exon_of(p["pos"])) for s in samples},
            clinvar_total=len(clin_gene), clinvar_plp=len(clin_plp),
            clinvar_plp_covered={s: len(covered_by[s]) for s in samples},
            exons=exon_rows,
            uncovered_plp=sorted(uncovered, key=lambda x: x["pos"]),
            annotated=[v["id"] for v in gene_vars],
            carriers={s: [dict(id=v["id"], rsid=v["rsid"], gt=v[f"{s}_gt"], sig=v["clnsig"], qc=v[f"{s}_qc"])
                          for v in gene_vars if (v.get(f"{s}_dosage") or 0) > 0
                          and v["sig_class"] in pathogenic_like] for s in samples},
        )
        # variante patogênica presente em 2+ membros da família (ex.: genitor e filho)
        for v in gene_vars:
            carriers = [s for s in samples if v.get(f"{s}_dosage")]
            if v["sig_class"] in pathogenic_like and len(carriers) >= 2:
                report["shared_pathogenic_het"].append(dict(
                    id=v["id"], gene=gene, rsid=v["rsid"], sig=v["clnsig"], carriers=carriers,
                    gt={s: v[f"{s}_gt"] for s in samples}, qc={s: v[f"{s}_qc"] for s in carriers}))

    # APOE ε
    for sname, s in samples.items():
        alle = {}
        for rs, (chrom, pos) in APOE_SNPS.items():
            r = s.lookup(chrom, pos, rs, "snv")
            alle[rs] = r[4] if r else None
        report["apoe"][sname] = apoe_genotype(alle.get("rs429358"), alle.get("rs7412"))
    report["apoe"]["transmission"] = apoe_transmission(report["apoe"])
    return report


def apoe_genotype(g1: str | None, g2: str | None) -> dict:
    out = dict(rs429358=g1, rs7412=g2, genotype=None, status="")
    if not g1 or not g2 or gt_kind(g1) != "snv" or gt_kind(g2) != "snv":
        out["status"] = tr("não determinável — SNP(s) ausente(s) ou sem chamada no chip",
                           "not determinable — SNP(s) missing or not called on the chip")
        return out
    a, b = sorted(g1), sorted(g2)
    het1, het2 = a[0] != a[1], b[0] != b[1]
    if het1 and het2:
        # duplo heterozigoto: ε2/ε4 (muito mais comum) ou ε1/ε3 (raríssimo)
        out["genotype"] = "ε2/ε4"
        out["status"] = tr("duplo heterozigoto: ε2/ε4 (ε1/ε3 é possível mas raríssimo; fase não observável)",
                           "double heterozygote: ε2/ε4 (ε1/ε3 is possible but very rare; phase not observable)")
        return out
    if het1:
        h = sorted([APOE_HAPLOTYPES[(a[0], b[0])], APOE_HAPLOTYPES[(a[1], b[0])]])
    elif het2:
        h = sorted([APOE_HAPLOTYPES[(a[0], b[0])], APOE_HAPLOTYPES[(a[0], b[1])]])
    else:
        h = [APOE_HAPLOTYPES[(a[0], b[0])]] * 2
    out["genotype"] = "/".join(h)
    n4 = out["genotype"].count("ε4")
    out["status"] = {0: tr("sem alelo ε4", "no ε4 allele"),
                     1: tr("uma cópia de ε4 (risco aumentado ~3×)", "one copy of ε4 (risk increased ~3×)"),
                     2: tr("duas cópias de ε4 (risco ~8–12×)", "two copies of ε4 (risk ~8–12×)")}[n4]
    if "ε2" in out["genotype"] and n4 == 0:
        out["status"] = tjoin("; ", [out["status"], tr("ε2 é associado a risco reduzido de Alzheimer tardio",
                                                       "ε2 is associated with a reduced risk of late-onset Alzheimer's")])
    return out


def apoe_transmission(apoe: dict) -> str:
    """Resume o que dá para concluir sobre o APOE do filho a partir dos genitores."""
    g = {s: (apoe.get(s) or {}).get("genotype") for s in FAMILY}
    f = g["filho"]
    parents = [p for p in PARENTS if g[p]]
    known = "; ".join(f"{LABELS[p]} {g[p]}" for p in parents)
    known_en = "; ".join(f"{LABELS_EN[p]} {g[p]}" for p in parents)
    if f:
        if not parents:
            return tr(f"Filho {f}; APOE dos genitores não determinado.", f"Child {f}; parents' APOE not determined.")
        fs = f.split("/")
        if len(parents) == 2:
            pa, ma = set(g["pai"].split("/")), set(g["mae"].split("/"))
            ok = (fs[0] in pa and fs[1] in ma) or (fs[1] in pa and fs[0] in ma)
            return (tr(f"{known}; Filho {f}: compatível com um alelo de cada genitor.",
                       f"{known_en}; Child {f}: consistent with one allele from each parent.") if ok
                    else tr(f"{known}; Filho {f}: combinação impossível pela herança — verificar dados.",
                            f"{known_en}; Child {f}: combination impossible by inheritance — check the data."))
        p = parents[0]
        shared = sorted({x for x in fs if x in set(g[p].split("/"))})
        return (tr(f"{known}; Filho {f}: alelo herdado {OF[p]} ∈ {{{', '.join(shared)}}}",
                   f"{known_en}; Child {f}: allele inherited {OF_EN[p]} ∈ {{{', '.join(shared)}}}") if shared
                else tr(f"{known}; Filho {f}: nenhum alelo compatível — verificar dados.",
                        f"{known_en}; Child {f}: no compatible allele — check the data."))
    if len(parents) == 2:
        combos = sorted({"/".join(sorted([a, b])) for a in set(g["pai"].split("/")) for b in set(g["mae"].split("/"))})
        return tr(f"{known}; APOE do filho não coberto pelo chip. Ele herdou um alelo de cada genitor, então o "
                  f"genótipo possível é: {' ou '.join(combos)}.",
                  f"{known_en}; the child's APOE is not covered by the chip. The child inherited one allele from each "
                  f"parent, so the possible genotype is: {' or '.join(combos)}.")
    if parents:
        p = parents[0]
        other, other_en = ("materno", "maternal") if p == "pai" else ("paterno", "paternal")
        alleles = sorted(set(g[p].split("/")))
        return tr(f"{known}; APOE do filho não coberto pelo chip. O filho necessariamente herdou um destes alelos "
                  f"{OF[p]}: {' ou '.join(alleles)}. O alelo {other} é desconhecido.",
                  f"{known_en}; the child's APOE is not covered by the chip. The child necessarily inherited one of "
                  f"these alleles {OF_EN[p]}: {' or '.join(alleles)}. The {other_en} allele is unknown.")
    return tr("APOE não determinável em nenhuma das amostras.", "APOE not determinable in any sample.")


# ===========================================================================
# 5. FARMACOGENÔMICA e METABOLISMO
# ===========================================================================
def load_pharmgkb(samples: dict[str, Sample]) -> list[dict]:
    d = REFS / "pharmgkb"
    if not (d / "clinical_annotations.tsv").exists():
        import zipfile
        zipfile.ZipFile(REFS / "pharmgkb_clinicalAnnotations.zip").extractall(d)
    alleles: dict[str, dict[str, dict]] = defaultdict(dict)
    with open(d / "clinical_ann_alleles.tsv", encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            g = r["Genotype/Allele"].strip()
            if re.fullmatch(r"[ACGT]{2}", g):
                alleles[r["Clinical Annotation ID"]][norm_gt(g)] = dict(text=r["Annotation Text"], function=r["Allele Function"])
    out = []
    with open(d / "clinical_annotations.tsv", encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            var = r["Variant/Haplotypes"].strip()
            if not re.fullmatch(r"rs\d+", var):
                continue
            level = r["Level of Evidence"].strip()
            if level == "4":
                continue
            aid = r["Clinical Annotation ID"]
            ann = alleles.get(aid)
            if not ann:
                continue
            ann_letters = set("".join(ann.keys()))
            row = dict(annotation_id=int(aid), rsid=var, gene=r["Gene"], level=level, score=float(r["Score"] or 0),
                       category=r["Phenotype Category"], drugs=r["Drug(s)"].replace(";", ", "),
                       phenotypes=r["Phenotype(s)"].replace(";", ", "), url=r["URL"],
                       genotypes=json.dumps({k: v["text"] for k, v in ann.items()}, ensure_ascii=False))
            any_hit = False
            for sname, s in samples.items():
                rec = s.lookup("", -1, var, "snv")
                gt = norm_gt(rec[4]) if rec and gt_kind(rec[4]) == "snv" and len(rec[4]) == 2 else None
                txt, note = None, ""
                if gt:
                    any_hit = True
                    if gt in ann:
                        txt = ann[gt]["text"]
                    else:
                        cg = norm_gt(gt.translate(COMP))
                        if not set(gt) <= ann_letters and cg in ann:
                            txt, note = ann[cg]["text"], tr("fita complementar", "complementary strand")
                row[f"{sname}_gt"] = gt
                row[f"{sname}_text"] = txt
                row[f"{sname}_note"] = note
            if any_hit:
                out.append(row)
    log(f"PharmGKB: {len(out):,} anotações clínicas (nível 1A–3) cobertas por algum chip")
    return out


def marker_call(m: dict, gt: str | None) -> tuple[int | None, str | None, str]:
    """Interpreta um genótipo num marcador de painel: (cópias do alelo de efeito, texto, nota).

    Conta quantas vezes o alelo de efeito (fita +) aparece. Se as letras do chip não cabem em
    {ref, effect} mas o complemento cabe, o chip leu a fita oposta e o genótipo é complementado.
    """
    if not gt or gt_kind(gt) != "snv":
        return None, None, ""
    note = ""
    other = m["ref"] if m["effect"] != m["ref"] else None
    valid = {m["effect"]} | ({other} if other else set())
    if other and not set(gt) <= valid and set(gt.translate(COMP)) <= valid:
        gt, note = gt.translate(COMP), tr("fita complementar", "complementary strand")
    if m.get("palindrome_ok"):
        note = tjoin("; ", [x for x in (note, tr("SNP palindrômico: fita + assumida", "palindromic SNP: + strand assumed")) if x])
    d = gt.count(m["effect"])
    return d, (m["interp"][d] if len(gt) == 2 else None), note


def allele_check(m: dict, clin: list[dict], observed: set[str]) -> str:
    """Confere se ref/effect do painel batem com o ClinVar ou, sem ClinVar, com as letras vistas nos chips."""
    pair = {m["ref"], m["effect"]}
    if clin:
        alle = {clin[0]["ref"]} | {c["alt"] for c in clin}
        return "ok (ClinVar)" if pair <= alle else tr(f"divergente do ClinVar {sorted(alle)}", f"differs from ClinVar {sorted(alle)}")
    if not observed:
        return ""
    if observed <= pair:
        return tr("ok (alelos do chip)", "ok (chip alleles)")
    if {x.translate(COMP) for x in observed} <= pair:
        return tr("ok (chip na fita oposta)", "ok (chip on the opposite strand)")
    return tr(f"divergente dos alelos do chip {sorted(observed)}", f"differs from the chip alleles {sorted(observed)}")


def marker_panel(panel: dict, samples: dict[str, Sample], clin_by_rs: dict[str, list[dict]]) -> list[dict]:
    """Painel de marcadores (YAML kind: markers): genótipo, cópias do alelo de efeito e interpretação por pessoa."""
    out = []
    for m in panel["items"]:
        row = {k: m[k] for k in ("rsid", "gene", "category", "name", "trait", "ref", "effect", "evidence")}
        row["panel"] = panel["id"]
        row["interp"] = json.dumps(m["interp"], ensure_ascii=False)
        src = m.get("source") or {}
        row["source_label"], row["source_url"] = src.get("label"), src.get("url")
        observed = set()
        for sname, s in samples.items():
            rec = s.lookup("", -1, m["rsid"], "snv")
            gt = rec[4] if rec else None
            d, txt, note = marker_call(m, gt)
            if d is not None:
                observed |= set(gt)
            row[f"{sname}_gt"] = norm_gt(gt) if gt else None
            row[f"{sname}_dosage"] = d
            row[f"{sname}_text"] = txt
            row[f"{sname}_note"] = note
        row["allele_check"] = allele_check(m, clin_by_rs.get(m["rsid"], []), observed)
        out.append(row)
    return out


# ===========================================================================
# 6. PAINÉIS DE GENES (YAML kind: genes) — ACMG SF, portador
# ===========================================================================
PLP = {"pathogenic", "likely_pathogenic"}


def gene_status(report: str, inheritance: str, calls: list[dict], n_artifacts: int, male: bool) -> tuple[str, str]:
    """Status de uma pessoa num gene: (nível, texto). Nível: achado | portador | artefato | nada.

    calls = chamadas P/LP com o alelo presente que NÃO são artefato. A regra 'report' vem do YAML:
    todas (dominante: uma cópia basta), bialelico (recessivo: precisa de duas) ou homozigoto:rsNNN.
    """
    if not calls:
        if n_artifacts:
            return "artefato", tr(f"{n_artifacts} chamada(s) P/LP classificada(s) como artefato provável",
                                  f"{n_artifacts} P/LP call(s) classified as likely artifact")
        return "nada", tr("nenhuma variante P/LP detectada entre as posições do chip",
                          "no P/LP variant detected among the chip positions")
    confirm = (tr(" — confirmar por exame clínico", " — confirm with a clinical test")
               if any(c["qc"] != "confiável" for c in calls) else tr(""))

    def with_confirm(pt: str, en: str) -> T:
        return tjoin("", [tr(pt, en), confirm])

    if report.startswith("homozigoto:"):
        rs = report.split(":", 1)[1]
        hit = [c for c in calls if c["rsid"] == rs]
        if any(c["dosage"] == 2 for c in hit):
            return "achado", with_confirm(f"homozigoto para {rs}", f"homozygous for {rs}")
        if hit:
            return "portador", tr(f"uma cópia de {rs} (portador; só o homozigoto é relatado)",
                                  f"one copy of {rs} (carrier; only homozygotes are reported)")
        ids = ", ".join(c["rsid"] or "?" for c in calls)
        return "portador", tr(f"variante P/LP fora da regra de relato ({ids})", f"P/LP variant outside the reporting rule ({ids})")
    copies = sum(c["dosage"] for c in calls)
    if report == "bialelico":
        if copies >= 2:
            phase = len(calls) > 1
            return "achado", with_confirm(
                f"{copies} cópias de variantes P/LP" + (" (variantes diferentes: a fase é desconhecida)" if phase else ""),
                f"{copies} copies of P/LP variants" + (" (different variants: phase is unknown)" if phase else ""))
        return "portador", with_confirm("portador de uma variante P/LP", "carrier of one P/LP variant")
    if inheritance == "XL" and not male and copies == 1:
        return "portador", with_confirm("portadora (heterozigota no X) de variante P/LP",
                                        "carrier (heterozygous on X) of a P/LP variant")
    n = len(calls)
    if n > 1:
        return "achado", with_confirm(f"{n} variante(s) P/LP com o alelo presente", f"{n} P/LP variant(s) with the allele present")
    hom = copies == 2
    return "achado", with_confirm(f"variante P/LP em {'homozigose' if hom else 'heterozigose'}",
                                  f"P/LP variant, {'homozygous' if hom else 'heterozygous'}")


def family_note(inheritance: str, levels: dict[str, str]) -> str:
    """Risco reprodutivo quando os genitores carregam variantes no mesmo gene."""
    carrier = {s for s, lv in levels.items() if lv in ("portador", "achado")}
    if inheritance == "AR" and {"pai", "mae"} <= carrier:
        return tr("Pai e mãe com variante P/LP neste gene: se as duas forem confirmadas, cada gestação tem 25% de chance "
                  "de um filho afetado. Procure aconselhamento genético.",
                  "Father and mother both carry a P/LP variant in this gene: if both are confirmed, each pregnancy has "
                  "a 25% chance of an affected child. Seek genetic counseling.")
    if inheritance == "XL" and "mae" in carrier:
        return tr("Mãe com variante P/LP no X: se confirmada, cada filho homem tem 50% de chance de herdá-la.",
                  "Mother carries a P/LP variant on the X: if confirmed, each son has a 50% chance of inheriting it.")
    return ""


def positions_by_chrom(s: Sample) -> dict[str, list[int]]:
    out: dict[str, list[int]] = defaultdict(list)
    for _, _, chrom, pos, _ in s.rows:
        out[chrom].append(pos)
    return {c: sorted(v) for c, v in out.items()}


def count_in(sorted_pos: list[int], start: int, end: int) -> int:
    return bisect_right(sorted_pos, end) - bisect_left(sorted_pos, start)


def gene_panel(panel: dict, samples: dict[str, Sample], genes: dict, tx: dict, clin_plp: dict[str, list[dict]],
               variants: list[dict], pos_index: dict[str, dict]) -> list[dict]:
    """Auditoria de um painel de genes: cobertura do chip, P/LP do ClinVar cobertas e status por pessoa."""
    out = []
    for g in panel["items"]:
        names = [g["gene"], *g["aliases"]]
        sym = next((n for n in names if n in genes), None)
        row = {k: g.get(k) for k in ("gene", "category", "condition", "inheritance", "report", "note", "limitation")}
        row["panel"] = panel["id"]
        row["refseq_symbol"] = sym
        known = [c for n in names for c in clin_plp.get(n, [])]
        row["clinvar_plp"] = len({c["clinvar_id"] for c in known})
        if sym:
            gr = genes[sym]
            row.update(chrom=gr["chrom"], start=gr["start"], end=gr["end"])
            tname, exons = canonical_coding_exons(tx[sym], g.get("transcript", ""))
            row["transcript"] = tname
        rows_g = [v for v in variants if v["sig_class"] in PLP and set(names) & set((v["genes"] or "").split(","))]
        levels = {}
        for sname, s in samples.items():
            male = s.stats["sex"] == "M"
            if sym:
                pos = pos_index[sname].get(gr["chrom"], [])
                row[f"{sname}_probes"] = count_in(pos, gr["start"], gr["end"])
                row[f"{sname}_probes_cds"] = sum(count_in(pos, e["cds_start"], e["cds_end"]) for e in exons if e["cds_start"])
            covered = {c["clinvar_id"] for c in known
                       if s.lookup(c["chrom"], c["pos"], c["rsid"], "snv" if allele_kind(c["ref"], c["alt"]) == "snv" else "indel")}
            row[f"{sname}_plp_covered"] = len(covered)
            carried = [v for v in rows_g if (v.get(f"{sname}_dosage") or 0) > 0]
            calls = [dict(id=v["id"], rsid=v["rsid"], dosage=v[f"{sname}_dosage"], qc=v[f"{sname}_qc"], gt=v[f"{sname}_gt"])
                     for v in carried]
            good = [c for c in calls if c["qc"] != "artefato provável"]
            level, text = gene_status(g["report"], g["inheritance"], good, len(calls) - len(good), male)
            levels[sname] = level
            row[f"{sname}_level"], row[f"{sname}_status"] = level, text
            row[f"{sname}_calls"] = json.dumps(calls, ensure_ascii=False)
        row["family_note"] = family_note(g["inheritance"], levels)
        if not sym:
            row["limitation"] = tjoin(" ", [x for x in (row["limitation"], tr(
                "Gene não encontrado na RefSeq hg19 (cobertura não calculada).",
                "Gene not found in RefSeq hg19 (coverage not computed).")) if x])
        out.append(row)
    n_find = sum(1 for r in out for s in samples if r.get(f"{s}_level") == "achado")
    log(f"Painel {panel['id']}: {len(out)} genes; {n_find} achado(s) por pessoa antes da confirmação")
    return out


# ===========================================================================
# QC POR CHAMADA
# Microarranjos têm alta taxa de falso-positivo para variantes ultrarraras
# (Weedon et al., BMJ 2021). Cada chamada portadora recebe um nível:
#   confiável | confirmar | artefato provável
# ===========================================================================
PAR = [("X", 60_001, 2_699_520), ("X", 154_931_044, 155_260_560)]
STRONG = {"pathogenic", "likely_pathogenic", "conflicting_pathogenic"}


def in_par(chrom: str, pos: int) -> bool:
    return any(chrom == c and s <= pos <= e for c, s, e in PAR)


def qc_rules(v: dict, sname: str, sex: str, kind: str) -> list[dict]:
    """Avalia cada regra de QC para uma amostra portadora (dosagem > 0).

    Retorna uma lista na ordem de avaliação: {id, rule, hit, note, level}. As regras de nível
    "artefato provável" vencem; "confirmar" só vale se nenhuma regra de artefato disparar.
    """
    gt = v.get(f"{sname}_gt") or ""
    d = v.get(f"{sname}_dosage")
    rare = bool(v["rare"])
    rare_plp = rare and v["sig_class"] in STRONG
    return [
        dict(id="indel_raro", rule=tr("Indel raro (codificação I/D do chip é inconsistente)",
                                      "Rare indel (the chip's I/D coding is inconsistent)"),
             hit=kind == "indel" and rare, level="artefato provável",
             note=tr("indel raro: a codificação I/D do chip não é confiável para este locus",
                     "rare indel: the chip's I/D coding is not reliable at this locus")),
        dict(id="homozigoto_raro", rule=tr("Homozigoto para variante P/LP rara em autossomo",
                                           "Homozygous for a rare P/LP variant on an autosome"),
             hit=d == 2 and rare_plp and v["chrom"] not in ("X", "Y", "MT") and len(gt) == 2,
             level="artefato provável",
             note=tr("homozigoto para variante patogênica rara — implausível, provável erro de sonda",
                     "homozygous for a rare pathogenic variant — implausible, likely a probe error")),
        dict(id="x_het_xy", rule=tr("Heterozigoto no X fora da PAR em indivíduo XY",
                                    "Heterozygous on X outside the PAR in an XY individual"),
             hit=v["chrom"] == "X" and sex == "M" and len(gt) == 2 and gt[0] != gt[1] and not in_par(v["chrom"], v["pos"]),
             level="artefato provável", note=tr("heterozigoto em X fora da PAR num indivíduo XY — impossível",
                                                "heterozygous on X outside the PAR in an XY individual — impossible")),
        dict(id="alelo_fora", rule=tr("Alelo observado fora do REF/ALT do ClinVar", "Observed allele outside ClinVar REF/ALT"),
             hit="alelo fora" in (v.get(f"{sname}_note") or ""), level="artefato provável",
             note=tr("alelo observado não corresponde ao REF/ALT do ClinVar",
                     "observed allele does not match ClinVar REF/ALT")),
        dict(id="mendeliana", rule=tr("Inconsistência mendeliana na família (pai/mãe × filho)",
                                      "Mendelian inconsistency in the family (father/mother × child)"),
             hit=v["inheritance"].startswith("inconsistente"), level="artefato provável",
             note=tr("inconsistência mendeliana neste locus", "Mendelian inconsistency at this locus")),
        dict(id="raro_plp", rule=tr("Variante P/LP rara chamada por microarranjo", "Rare P/LP variant called by a genotyping array"),
             hit=rare_plp, level="confirmar",
             note=tr("variante rara chamada por microarranjo: confirmar por Sanger/NGS clínico",
                     "rare variant called by an array: confirm with clinical Sanger/NGS")),
    ]


def qc_level(rules: list[dict]) -> tuple[str, list[str]]:
    """Combina as regras disparadas em (nível, notas)."""
    art = [r["note"] for r in rules if r["hit"] and r["level"] == "artefato provável"]
    if art:
        return "artefato provável", art
    conf = [r["note"] for r in rules if r["hit"] and r["level"] == "confirmar"]
    return ("confirmar", conf) if conf else ("confiável", [])


def call_qc(v: dict, samples: dict[str, Sample], kind: str) -> None:
    notes_all = []
    for sname, s in samples.items():
        level, notes = None, []
        if v.get(f"{sname}_dosage"):
            level, notes = qc_level(qc_rules(v, sname, s.stats["sex"], kind))
        v[f"{sname}_qc"] = level
        if notes:
            notes_all.append(tjoin("", [tr(f"{sname}: ", f"{LABELS_EN[sname].lower()}: "), tjoin("; ", notes)]))
    v["qc_note"] = tjoin(" | ", notes_all)


# ===========================================================================
# MONTAGEM DAS VARIANTES ANOTADAS
# ===========================================================================
def build_variants(samples: dict[str, Sample], matched: list[dict], filho_sex: str) -> list[dict]:
    rows = []
    for c in matched:
        if c["sig_class"] not in RELEVANT_CLASSES and not c["eoad_gene"]:
            continue
        ak = allele_kind(c["ref"], c["alt"])
        kind = "snv" if ak == "snv" else "indel"
        v = dict(c)
        any_called = False
        for sname, s in samples.items():
            r = s.lookup(c["chrom"], c["pos"], c["rsid"], kind)
            if r is None:
                v[f"{sname}_gt"], v[f"{sname}_dosage"], v[f"{sname}_zyg"], v[f"{sname}_note"], v[f"{sname}_probe"] = (None,) * 4 + (None,)
                continue
            gt = r[4]
            d, note = dosage(gt, c["ref"], c["alt"])
            # posição de SNV deve coincidir (rsID pode ter sido reatribuído)
            if kind == "snv" and r[3] != c["pos"]:
                note = tjoin("; ", [x for x in (note, tr(f"posição no chip {r[3]}", f"chip position {r[3]}")) if x])
            v[f"{sname}_gt"] = gt
            v[f"{sname}_dosage"] = d
            v[f"{sname}_zyg"] = zygosity(gt, d, c["chrom"], samples[sname].stats["sex"])
            v[f"{sname}_note"] = note
            v[f"{sname}_probe"] = r[0]
            any_called = any_called or d is not None
        if not any_called and not c["eoad_gene"]:
            continue
        if all(v.get(f"{s}_gt") is None for s in samples):
            continue
        v["inheritance"] = transmission(c["chrom"], v.get("pai_dosage"), v.get("filho_dosage"), filho_sex,
                                        d_mae=v.get("mae_dosage"), has_mae="mae" in samples)
        af = c["af_exac"] if c["af_exac"] is not None else c["af_tgp"]
        v["rare"] = int(af is not None and af < 0.01 or (af is None and c["sig_class"] in ("pathogenic", "likely_pathogenic")))
        call_qc(v, samples, kind)
        rows.append(v)
    rows.sort(key=lambda v: (CHROMS.index(v["chrom"]), v["pos"]))
    for i, v in enumerate(rows, start=1):
        v["id"] = i
    return rows


# ===========================================================================
# GRAVAÇÃO SQLITE
# ===========================================================================
VARIANT_COLS = ["id", "rsid", "chrom", "pos", "ref", "alt", "gene", "genes", "clinvar_id", "allele_id", "clnsig",
                "clnsigconf", "sig_class", "sig_classes", "review_status", "stars", "conditions", "consequence",
                "variant_type", "hgvs", "af_exac", "af_tgp", "rare", "eoad_gene"] + \
    [f"{s}_{f}" for s in FAMILY for f in ("probe", "gt", "dosage", "zyg", "note", "qc")] + ["inheritance", "qc_note"]


def write_db(samples, variants, genes, cyto, eoad, qc, pgx, panels, markers, gene_rows, clinvar_date) -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()
    con = sqlite3.connect(DB_PATH)
    con.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    cur = con.cursor()

    for sname, s in samples.items():
        st = s.stats
        cur.execute("INSERT INTO samples VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (sname, tr(LABELS[sname], LABELS_EN[sname]), s.path.name, st["n_rows"], st["n_called"], st["n_nocall"],
                     st["call_rate"], st["sex"], st["chip"], json.dumps(st)))
        cur.executemany("INSERT INTO genotypes(sample, probe, rsid, chrom, pos, gt) VALUES (?,?,?,?,?,?)",
                        ((sname, p, rs, c, pos, gt) for p, rs, c, pos, gt in s.rows))

    cur.executemany(f"INSERT INTO variants({','.join(VARIANT_COLS)}) VALUES ({','.join('?' * len(VARIANT_COLS))})",
                    ([v.get(k) for k in VARIANT_COLS] for v in variants))
    cur.execute("INSERT INTO variants_fts(rowid, rsid, gene, genes, conditions, clnsig, consequence) "
                "SELECT id, rsid, gene, genes, conditions, clnsig, consequence FROM variants")

    cur.executemany("INSERT INTO genes VALUES (?,?,?,?,?)",
                    ((g["symbol"], g["chrom"], g["start"], g["end"], g["strand"]) for g in genes.values()
                     if g["chrom"] in CHROMS))
    cur.executemany("INSERT INTO cytobands VALUES (?,?,?,?,?)", cyto)

    pg_cols = ["annotation_id", "rsid", "gene", "level", "score", "category", "drugs", "phenotypes", "url", "genotypes"] + \
        [f"{s}_{f}" for s in FAMILY for f in ("gt", "text", "note")]
    cur.executemany(f"INSERT INTO pgx({','.join(pg_cols)}) VALUES ({','.join('?' * len(pg_cols))})",
                    ([r.get(k) for k in pg_cols] for r in pgx))

    pn_cols = ["id", "kind", "ord", "tab", "tab_label", "icon", "title", "description", "disclaimer", "version",
               "source_label", "source_url", "file", "n_items"]
    cur.executemany(f"INSERT INTO panels({','.join(pn_cols)}) VALUES ({','.join('?' * len(pn_cols))})", (
        (p["id"], p["kind"], p.get("order", 99), p["tab"], p["tab_label"], p.get("icon"), p["title"], p["description"],
         p.get("disclaimer"), p.get("version"), p["source"].get("label"), p["source"].get("url"), p["file"], len(p["items"]))
        for p in panels))
    mk_cols = ["panel", "rsid", "gene", "category", "name", "trait", "ref", "effect", "evidence", "interp",
               "source_label", "source_url", "allele_check"] + [f"{s}_{f}" for s in FAMILY for f in ("gt", "dosage", "text", "note")]
    cur.executemany(f"INSERT INTO panel_markers({','.join(mk_cols)}) VALUES ({','.join('?' * len(mk_cols))})",
                    ([r.get(k) for k in mk_cols] for r in markers))
    gn_cols = ["panel", "gene", "refseq_symbol", "category", "condition", "inheritance", "report", "note", "limitation",
               "chrom", "start", "end", "transcript", "clinvar_plp"] + \
        [f"{s}_{f}" for s in FAMILY for f in ("probes", "probes_cds", "plp_covered", "level", "status", "calls")] + ["family_note"]
    cur.executemany(f"INSERT INTO panel_genes({','.join(gn_cols)}) VALUES ({','.join('?' * len(gn_cols))})",
                    ([r.get(k) for k in gn_cols] for r in gene_rows))

    cur.executemany("INSERT INTO reports VALUES (?,?)", [
        ("eoad", json.dumps(eoad, ensure_ascii=False)),
        ("inheritance_qc", json.dumps(qc, ensure_ascii=False)),
    ])
    # traduções de todos os textos bilíngues criados neste processamento (i18n.tr registra cada par)
    cur.executemany("INSERT OR REPLACE INTO i18n VALUES (?,?)", sorted(RUNTIME.items()))
    cur.executemany("INSERT INTO meta VALUES (?,?)", [
        ("build", "GRCh37/hg19"),
        ("clinvar_date", clinvar_date),
        ("processed_at", time.strftime("%Y-%m-%d %H:%M:%S")),
        ("n_variants", str(len(variants))),
        ("samples", ",".join(samples)),
    ])
    con.commit()
    con.execute("VACUUM")
    con.close()


def clinvar_file_date() -> str:
    with gzip.open(REFS / "clinvar_GRCh37.vcf.gz", "rt") as f:
        for line in f:
            if line.startswith("##fileDate="):
                return line.strip().split("=", 1)[1]
            if not line.startswith("##"):
                break
    return "?"


def main() -> None:
    global DB_PATH
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for s in FAMILY:
        name = INPUT_NAMES[s]
        ap.add_argument(f"--{name}", dest=s, default=str(ROOT / "gen" / f"{name}.csv"),
                        help=f"CSV {OF[s]} (padrão gen/{name}.csv{'' if s == 'filho' else '; opcional'})")
    ap.add_argument("--db", default=str(DB_PATH), help="banco de saída (padrão data/genome.db)")
    args = ap.parse_args()
    DB_PATH = Path(args.db)

    missing = [p for p in ("clinvar_GRCh37.vcf.gz", "ncbiRefSeqCurated_hg19.txt.gz", "cytoBand_hg19.txt.gz",
                           "pharmgkb_clinicalAnnotations.zip") if not (REFS / p).exists()]
    if missing:
        sys.exit(f"Referências ausentes: {missing}. Rode antes: py backend/download_refs.py")

    t0 = time.time()
    paths = {s: Path(getattr(args, s)) for s in FAMILY}
    if not paths["filho"].exists():
        sys.exit(f"Arquivo do filho não encontrado: {paths['filho']}")
    if not any(paths[p].exists() for p in PARENTS):
        sys.exit("É preciso pelo menos um genitor (gen/father.csv ou gen/mother.csv).")
    for p in PARENTS:
        if not paths[p].exists():
            log(f"{LABELS[p]}: {paths[p]} não encontrado — análise sem {LABELS[p].lower()}")
    # ordem fixa pai, mãe, filho (só quem tem arquivo)
    samples = {s: Sample(s, paths[s]).load() for s in FAMILY if paths[s].exists()}
    for n, s in samples.items():
        log(f"{n}: {s.stats['n_rows']:,} sondas, call rate {s.stats['call_rate']:.2%}, sexo {s.stats['sex']}, {s.stats['chip']}")

    genes, tx = load_refseq()
    cyto = load_cytobands()
    log(f"RefSeq: {len(genes):,} genes")

    panels = load_panels()  # panels/*.yaml (erros de formato param o pipeline com mensagem clara)
    audit = frozenset(n for p in panels if p["kind"] == "genes" for g in p["items"] for n in [g["gene"], *g["aliases"]])
    matched, clin_eoad, panel_plp = scan_clinvar(samples, audit)
    clin_by_rs: dict[str, list[dict]] = defaultdict(list)
    for c in matched:
        if c["rsid"]:
            clin_by_rs[c["rsid"]].append(c)

    filho_sex = samples["filho"].stats["sex"]
    variants = build_variants(samples, matched, filho_sex)
    log(f"Variantes clinicamente relevantes retidas: {len(variants):,}")

    eoad = eoad_audit(samples, tx, clin_eoad, variants)
    qc = inheritance_qc(samples)
    for p, d in qc["duos"].items():
        log(f"QC herança {LABELS[p]}→Filho: {d['autosomal_compared']:,} SNPs autossômicos comparados; "
            f"inconsistência mendeliana {d['mendelian_error_rate']:.3%}")
    if qc["trio"]:
        t = qc["trio"]
        log(f"QC trio: {t['trio_compared']:,} SNPs; erro mendeliano {t['trio_error_rate']:.3%}; "
            f"{t['phased_rate']:.1%} dos heterozigotos do filho com origem resolvida")
    pgx = load_pharmgkb(samples)
    pos_index = {n: positions_by_chrom(s) for n, s in samples.items()}
    markers, gene_rows = [], []
    for p in panels:
        if p["kind"] == "markers":
            markers += marker_panel(p, samples, clin_by_rs)
        else:
            gene_rows += gene_panel(p, samples, genes, tx, panel_plp, variants, pos_index)

    write_db(samples, variants, genes, cyto, eoad, qc, pgx, panels, markers, gene_rows, clinvar_file_date())
    log(f"OK -> {DB_PATH} ({DB_PATH.stat().st_size/1e6:.1f} MB) em {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
