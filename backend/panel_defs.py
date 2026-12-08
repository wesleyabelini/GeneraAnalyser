"""
panel_defs.py — painéis temáticos definidos em arquivos YAML (pasta panels/ na raiz do projeto).

Adicionar uma sessão nova ao app = escrever um arquivo YAML, sem programar. Dois tipos:

  kind: markers   lista de SNPs com alelo de efeito e interpretação para 0, 1 e 2 cópias
                  (ex.: metabolismo, características)
  kind: genes     lista de genes auditados: cobertura do chip, variantes P/LP do ClinVar e status
                  por pessoa (ex.: genes acionáveis ACMG SF, portador de doenças recessivas)

Inglês: cada texto pode ter uma tradução no campo irmão com sufixo _en (title_en, name_en, interp_en…).
Sem tradução, o texto em português aparece também na interface em inglês.

Valide um arquivo antes de reprocessar:
    py backend/panel_defs.py            # valida todos e mostra um resumo (e quantas traduções faltam)
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from i18n import tr  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PANELS_DIR = ROOT / "panels"
# Campos de texto que aceitam tradução <campo>_en
PANEL_TEXT = ("title", "tab_label", "description", "disclaimer")
MARKER_TEXT = ("category", "name", "trait")
GENE_TEXT = ("category", "condition", "note", "limitation")

EVIDENCE = {
    "forte": "Associação replicada em grandes estudos ou mecanismo bem conhecido; efeito claro.",
    "moderada": "Associação replicada, mas com efeito pequeno ou dependente de ambiente e ancestralidade.",
    "fraca": "Poucos estudos ou resultados conflitantes; trate como curiosidade.",
}
INHERITANCE = {"AD": "autossômica dominante", "AR": "autossômica recessiva", "SD": "semidominante",
               "XL": "ligada ao X"}
REQUIRED = {"id", "kind", "title", "tab", "tab_label", "description", "source"}


class PanelError(ValueError):
    pass


def _check_marker(p: str, i: int, m: dict) -> None:
    where = f"{p}: marcador #{i + 1} ({m.get('rsid', '?')})"
    for k in ("rsid", "gene", "category", "name", "trait", "ref", "effect", "interp", "evidence"):
        if k not in m:
            raise PanelError(f"{where}: falta o campo '{k}'")
    if not re.fullmatch(r"rs\d+", str(m["rsid"])):
        raise PanelError(f"{where}: rsid deve ser 'rs' seguido de números")
    for k in ("ref", "effect"):
        if m[k] not in ("A", "C", "G", "T"):
            raise PanelError(f"{where}: {k} deve ser A, C, G ou T (fita + do GRCh37)")
    if is_palindromic(m["ref"], m["effect"]) and not m.get("palindrome_ok"):
        raise PanelError(f"{where}: SNP palindrômico ({m['ref']}/{m['effect']}): a fita não pode ser conferida. "
                         "Escolha outro SNP em desequilíbrio de ligação ou declare 'palindrome_ok: true' "
                         "(a fita + será assumida e o app avisará)")
    for k in ("interp", "interp_en"):
        if k not in m:
            continue
        if not isinstance(m[k], list) or len(m[k]) != 3 or not all(isinstance(x, str) for x in m[k]):
            raise PanelError(f"{where}: {k} deve ter 3 textos (0, 1 e 2 cópias do alelo de efeito); "
                             "um texto com ': ' precisa de aspas no YAML")
    if m["evidence"] not in EVIDENCE:
        raise PanelError(f"{where}: evidence deve ser {', '.join(EVIDENCE)}")


def _check_gene(p: str, i: int, g: dict) -> None:
    where = f"{p}: gene #{i + 1} ({g.get('gene', '?')})"
    for k in ("gene", "category", "condition", "inheritance"):
        if k not in g:
            raise PanelError(f"{where}: falta o campo '{k}'")
    if g["inheritance"] not in INHERITANCE:
        raise PanelError(f"{where}: inheritance deve ser {', '.join(INHERITANCE)}")
    rep = g.get("report") or default_report(g["inheritance"])
    if rep not in ("todas", "bialelico") and not re.fullmatch(r"homozigoto:rs\d+", rep):
        raise PanelError(f"{where}: report deve ser 'todas', 'bialelico' ou 'homozigoto:rsNNN'")


def is_palindromic(a: str, b: str) -> bool:
    """A/T e C/G: o complemento de um alelo é o outro, então a letra não revela a fita."""
    return {a, b} in ({"A", "T"}, {"C", "G"})


def default_report(inheritance: str) -> str:
    """O que conta como achado: dominante = qualquer variante P/LP; recessivo = duas cópias."""
    return "bialelico" if inheritance == "AR" else "todas"


def bilingual(d: dict, fields: tuple[str, ...], where: str, missing: list[str]) -> None:
    """Troca cada texto por um T (português + .en) usando o campo <campo>_en, se existir."""
    for f in fields:
        if d.get(f) in (None, ""):
            continue
        en = d.pop(f"{f}_en", None)
        if en is None:
            missing.append(f"{where}.{f}")
        d[f] = tr(d[f], en)
    src = d.get("source")
    if isinstance(src, dict) and src.get("label"):
        src["label"] = tr(src["label"], src.pop("label_en", None))
    if "interp" in d:
        en = d.pop("interp_en", None)
        if en is None:
            missing.append(f"{where}.interp")
        elif not isinstance(en, list) or len(en) != 3:
            raise PanelError(f"{where}: interp_en deve ter 3 textos, como interp")
        d["interp"] = [tr(pt, en[i] if en else None) for i, pt in enumerate(d["interp"])]


def load_panel(path: Path) -> dict:
    p = path.name
    try:
        d = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        raise PanelError(f"{p}: YAML inválido — {e}") from None
    if not isinstance(d, dict):
        raise PanelError(f"{p}: o arquivo deve ser um dicionário (chave: valor)")
    miss = REQUIRED - d.keys()
    if miss:
        raise PanelError(f"{p}: faltam os campos {sorted(miss)}")
    if d["kind"] == "markers":
        items = d.get("markers") or []
        for i, m in enumerate(items):
            _check_marker(p, i, m)
        key = "rsid"
    elif d["kind"] == "genes":
        items = d.get("genes") or []
        for i, g in enumerate(items):
            _check_gene(p, i, g)
            g.setdefault("report", default_report(g["inheritance"]))
            g.setdefault("aliases", [])
        key = "gene"
    else:
        raise PanelError(f"{p}: kind deve ser 'markers' ou 'genes'")
    if not items:
        raise PanelError(f"{p}: o painel não tem itens")
    seen = [x[key] for x in items]
    dup = {x for x in seen if seen.count(x) > 1}
    if dup:
        raise PanelError(f"{p}: itens repetidos {sorted(dup)}")
    missing: list[str] = []
    bilingual(d, PANEL_TEXT, p, missing)
    for x in items:
        bilingual(x, MARKER_TEXT if d["kind"] == "markers" else GENE_TEXT, f"{p}:{x[key]}", missing)
    d["items"] = items
    d["file"] = p
    d["missing_en"] = missing
    return d


def load_panels(folder: Path = PANELS_DIR) -> list[dict]:
    """Todos os painéis da pasta, na ordem do campo 'order' (e depois do nome do arquivo)."""
    panels = [load_panel(f) for f in sorted(folder.glob("*.yaml"))]
    ids = [p["id"] for p in panels]
    dup = {x for x in ids if ids.count(x) > 1}
    if dup:
        raise PanelError(f"ids de painel repetidos: {sorted(dup)}")
    return sorted(panels, key=lambda p: (p.get("order", 99), p["file"]))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        for pnl in load_panels():
            miss = pnl["missing_en"]
            print(f"ok  {pnl['file']:<24} {pnl['kind']:<8} {len(pnl['items']):>3} itens  aba '{pnl['tab_label']}' / "
                  f"'{pnl['tab_label'].en}'  ({pnl['title']})" + (f"  · {len(miss)} texto(s) sem _en" if miss else ""))
            for m in miss[:5]:
                print(f"      sem tradução: {m}")
    except PanelError as e:
        sys.exit(f"ERRO: {e}")
