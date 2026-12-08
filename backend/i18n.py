"""
i18n.py: textos em português e inglês.

Como funciona
- O banco guarda os textos em português (o console SQL e os exercícios continuam iguais).
- Todo texto gerado para pessoas é criado com tr("pt", "en"), que devolve um T: uma str (o português) com o
  atributo .en. O pipeline grava os pares na tabela i18n; o servidor registra os pares criados em tempo de execução.
- Com ?lang=en, um middleware do servidor troca, nas respostas JSON, cada string que tem tradução (busca exata).

Regras
- Nunca passe por tr() um valor que é CHAVE (QC "confiável", nível "achado", evidência "forte", classe ClinVar,
  ids de amostra): a interface compara esses valores e os traduz sozinha. Use tr() só para frases e rótulos.
- Concatenação comum de str perde o inglês: use tjoin() e tfmt(), ou monte os dois idiomas e chame tr().
"""
from __future__ import annotations

from typing import Any, Iterable, Mapping

LANGS = ("pt", "en")
# Pares criados neste processo (servidor/learn): a tradução vale para qualquer resposta seguinte.
RUNTIME: dict[str, str] = {}
# Campos cujos valores são chaves/dados (nunca traduzir, mesmo que coincidam com um texto traduzido).
ENUM_KEYS = {
    "id", "rsid", "gene", "genes", "chrom", "probe", "panel", "kind", "tab", "icon", "level", "evidence", "qc",
    "sig_class", "sig_classes", "sample", "family", "rows", "sql", "source", "code", "file",
    "ref", "alt", "effect", "gt", "zyg", "inheritance_key", "report", "url", "carriers", "missing_in", "parent",
}
ENUM_SUFFIXES = ("_qc", "_level", "_gt", "_probe", "_zyg", "_id", "_url", "_key")
# Valores que são chaves em qualquer campo: nunca traduzir (a interface os compara e traduz por conta própria).
KEY_VALUES = {"pai", "mae", "filho", "confiável", "confirmar", "artefato provável", "achado", "portador", "artefato",
              "nada", "forte", "moderada", "fraca", "todas", "bialelico"}


class T(str):
    """str em português com a tradução em .en (sem tradução, .en == o próprio texto)."""
    en: str

    def __new__(cls, pt: str, en: str | None = None) -> "T":
        obj = str.__new__(cls, pt)
        obj.en = str(en) if en is not None else str(pt)
        if obj.en != str(obj):
            RUNTIME[str(obj)] = obj.en
        return obj


def tr(pt: Any, en: Any = None) -> T:
    return T(str(pt), None if en is None else str(en))


def en_of(x: Any) -> str:
    return getattr(x, "en", str(x))


def tjoin(sep: str | T, parts: Iterable[Any]) -> T:
    parts = list(parts)
    return T(str(sep).join(str(p) for p in parts), en_of(sep).join(en_of(p) for p in parts))


def tfmt(template: T, **kw: Any) -> T:
    """tfmt(tr("{n} cópias", "{n} copies"), n=2): formata os dois idiomas (argumentos T usam o seu .en)."""
    return T(str(template).format(**{k: str(v) for k, v in kw.items()}),
             en_of(template).format(**{k: en_of(v) for k, v in kw.items()}))


def L(lang: str, pt: str, en: str) -> str:
    """Escolha direta quando o idioma já é conhecido (prompts do LLM, por exemplo)."""
    return en if lang == "en" else pt


def collect(obj: Any, out: dict[str, str]) -> None:
    """Recolhe os pares pt→en de todos os T dentro de obj (dict/list/tuple)."""
    if isinstance(obj, T):
        if obj.en != str(obj):
            out[str(obj)] = obj.en
    elif isinstance(obj, dict):
        for v in obj.values():
            collect(v, out)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            collect(v, out)


def _skip(key: str | None) -> bool:
    return key is not None and (key in ENUM_KEYS or key.endswith(ENUM_SUFFIXES))


def localize(obj: Any, table: Mapping[str, str], key: str | None = None) -> Any:
    """Troca strings pelo inglês (busca exata em table), exceto nos campos de chave/dados.

    Em "links" ({rótulo: url}) traduz só os rótulos.
    """
    if key == "links" and isinstance(obj, dict):
        return {table.get(k, k): v for k, v in obj.items()}
    if _skip(key) and not isinstance(obj, dict):  # chave protegida: o valor (ou a lista) fica igual; objetos são percorridos
        return obj
    if isinstance(obj, str):
        return obj if obj in KEY_VALUES else table.get(obj, obj)
    if isinstance(obj, dict):
        return {k: localize(v, table, k) for k, v in obj.items()}
    if isinstance(obj, list):
        return [localize(v, table, key) for v in obj]
    return obj
