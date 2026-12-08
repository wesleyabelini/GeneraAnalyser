"""
check_privacy.py: impede que dados genéticos ou pessoais entrem no repositório.
Blocks genetic or personal data from being committed.

Verifica os arquivos que o git vai versionar (o índice: arquivos já versionados + os adicionados com `git add`):
  1. caminhos proibidos: gen/, data/ e extensões de dados (.csv, .tsv, .vcf, .db, .sqlite…);
  2. conteúdo com cara de genótipo bruto (linhas "rsID, cromossomo, posição, genótipo");
  3. notebooks com saídas ou execution_count (as saídas mostram genótipos);
  4. arquivos grandes (> 5 MB) e caminhos pessoais (C:\\Users\\nome, /home/nome);
  5. termos privados listados em .privacy-terms (arquivo local, fora do git: nomes, e-mails, resultados).

Uso:
    py tools/check_privacy.py                  # verifica o índice (o que será commitado)
    py tools/check_privacy.py --install-hook   # instala como pre-commit hook deste clone
Sai com código 1 se encontrar algum problema.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SELF = "tools/check_privacy.py"
TERMS_FILE = ROOT / ".privacy-terms"
MAX_BYTES = 5 * 1024 * 1024

BLOCKED_DIRS = ("gen/", "data/")
BLOCKED_EXT = (".csv", ".tsv", ".vcf", ".vcf.gz", ".bcf", ".bam", ".cram", ".db", ".sqlite", ".sqlite3",
               ".db-wal", ".db-shm", ".db-journal", ".parquet", ".feather", ".pkl")
# Linha típica de arquivo bruto de genotipagem (Genera, 23andMe, AncestryDNA, MyHeritage…):
# rsID/sonda, cromossomo, posição, genótipo — separados por vírgula, tab ou espaço.
GENOTYPE_ROW = re.compile(
    r'^\s*"?(?:rs\d+|i\d+|Affx-\d+|[A-Za-z_]*rs\d+)"?[,\t ]+"?(?:[1-9]|1\d|2[0-2]|X|Y|XY|MT|M)"?[,\t ]+"?\d{1,10}"?'
    r'[,\t ]+"?(?:[ACGTID-]{1,2}|[ACGT]"?[,\t ]+"?[ACGT])"?\s*$')
GENOTYPE_ROWS_MAX = 5  # alguns exemplos didáticos em texto são aceitáveis; um dump não
PERSONAL_PATH = re.compile(r"(?i)\b[A-Z]:[\\/]+Users[\\/]+(?!Public\b)[^\\/\s\"']+|/home/[a-z][\w.-]+|/Users/(?!Shared\b)[A-Za-z][\w.-]+")


def git(*args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=True).stdout


def indexed_files() -> list[str]:
    return [p for p in git("ls-files", "-z", "--cached").decode("utf-8").split("\0") if p]


def blob(path: str) -> bytes:
    """Conteúdo como está no índice (o que será commitado), não no disco."""
    return git("show", f":{path}")


def private_terms() -> list[str]:
    if not TERMS_FILE.exists():
        return []
    lines = TERMS_FILE.read_text(encoding="utf-8").splitlines()
    return [t.strip() for t in lines if t.strip() and not t.lstrip().startswith("#")]


def check_notebook(data: bytes) -> list[str]:
    try:
        nb = json.loads(data)
    except ValueError:
        return ["notebook inválido (JSON)"]
    bad = sum(1 for c in nb.get("cells", []) if c.get("outputs") or c.get("execution_count"))
    return [f"{bad} célula(s) com saída/execution_count; limpe com: "
            "py -m jupyter nbconvert --clear-output --inplace notebooks/*.ipynb"] if bad else []


def check_file(path: str, data: bytes, terms: list[str]) -> list[str]:
    low = path.lower()
    problems = []
    if low.startswith(BLOCKED_DIRS):
        problems.append("pasta de dados pessoais (gen/ ou data/)")
    if low.endswith(BLOCKED_EXT):
        problems.append("extensão de arquivo de dados")
    if len(data) > MAX_BYTES:
        problems.append(f"arquivo grande ({len(data) / 1e6:.1f} MB)")
    if path == SELF or b"\0" in data[:8000]:
        return problems  # binário (ou este script): só as regras de caminho e tamanho
    text = data.decode("utf-8", errors="replace")
    if low.endswith(".ipynb"):
        problems += check_notebook(data)
    rows = sum(1 for line in text.splitlines() if GENOTYPE_ROW.match(line))
    if rows > GENOTYPE_ROWS_MAX:
        problems.append(f"{rows} linhas com formato de genótipo bruto")
    for m in sorted(set(PERSONAL_PATH.findall(text)))[:3]:
        problems.append(f"caminho pessoal: {m}")
    for t in terms:
        if t.lower() in text.lower():
            problems.append(f"termo privado de .privacy-terms: {t[:3]}…")
    return problems


def install_hook() -> None:
    hooks = Path(git("rev-parse", "--git-path", "hooks").decode().strip())
    hook = (ROOT / hooks) if not hooks.is_absolute() else hooks
    hook.mkdir(parents=True, exist_ok=True)
    target = hook / "pre-commit"
    target.write_text("#!/bin/sh\n# Instalado por tools/check_privacy.py\n"
                      "for py in py python3 python; do\n"
                      '  command -v "$py" >/dev/null 2>&1 && exec "$py" tools/check_privacy.py\n'
                      "done\n"
                      'echo "check_privacy: Python não encontrado" >&2; exit 1\n',
                      encoding="utf-8", newline="\n")
    print(f"pre-commit hook instalado em {target}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--install-hook", action="store_true", help="instala como pre-commit hook deste clone")
    args = ap.parse_args()
    if args.install_hook:
        install_hook()
        return 0
    terms = private_terms()
    failures = {}
    files = indexed_files()
    for path in files:
        try:
            data = blob(path)
        except subprocess.CalledProcessError:
            continue  # removido do índice
        problems = check_file(path, data, terms)
        if problems:
            failures[path] = problems
    if failures:
        print("Privacidade: BLOQUEADO. Estes arquivos não podem ir para o git:\n")
        for path, problems in failures.items():
            print(f"  {path}")
            for p in problems:
                print(f"      - {p}")
        print("\nRemova do índice com `git rm --cached <arquivo>` (o arquivo continua no disco) ou corrija o conteúdo.")
        return 1
    extra = f", {len(terms)} termo(s) privado(s)" if terms else ", sem .privacy-terms"
    print(f"Privacidade: OK ({len(files)} arquivos verificados{extra}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
