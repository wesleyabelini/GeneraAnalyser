"""
Baixa (uma única vez) as bases públicas de referência usadas pelo pipeline.

Nenhum dado genético pessoal sai da máquina: este script apenas FAZ DOWNLOAD
de dumps públicos. Depois disso, todo o processamento é 100% offline.

Uso:
    py backend/download_refs.py            # baixa o que estiver faltando
    py backend/download_refs.py --force    # rebaixa tudo
"""
from __future__ import annotations

import argparse
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REFS = ROOT / "data" / "refs"

SOURCES = {
    # ClinVar consolidado, coordenadas GRCh37 (mesma build dos arquivos do chip)
    "clinvar_GRCh37.vcf.gz": "https://ftp.ncbi.nlm.nih.gov/pub/clinvar/vcf_GRCh37/clinvar.vcf.gz",
    # Modelos de transcritos RefSeq curados (hg19) -> genes e exons
    "ncbiRefSeqCurated_hg19.txt.gz": "https://hgdownload.soe.ucsc.edu/goldenPath/hg19/database/ncbiRefSeqCurated.txt.gz",
    # Bandas citogenéticas (hg19) -> ideograma
    "cytoBand_hg19.txt.gz": "https://hgdownload.soe.ucsc.edu/goldenPath/hg19/database/cytoBand.txt.gz",
    # Anotações clínicas de farmacogenômica (PharmGKB / ClinPGx, CC BY-SA 4.0)
    "pharmgkb_clinicalAnnotations.zip": "https://api.clinpgx.org/v1/download/file/data/clinicalAnnotations.zip",
}


def download(name: str, url: str, force: bool) -> None:
    dest = REFS / name
    if dest.exists() and dest.stat().st_size > 0 and not force:
        print(f"[ok]   {name} já existe ({dest.stat().st_size/1e6:.1f} MB)")
        return
    tmp = dest.with_suffix(dest.suffix + ".part")
    print(f"[get]  {name} <- {url}")
    req = urllib.request.Request(url, headers={"User-Agent": "GeneraAnalyser/1.0 (local research tool)"})
    with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while chunk := r.read(1 << 20):
            f.write(chunk)
            done += len(chunk)
            if total:
                sys.stdout.write(f"\r       {done/1e6:7.1f} / {total/1e6:.1f} MB")
                sys.stdout.flush()
    print()
    tmp.replace(dest)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    REFS.mkdir(parents=True, exist_ok=True)
    for name, url in SOURCES.items():
        download(name, url, args.force)
    print("Referências prontas em", REFS)


if __name__ == "__main__":
    main()
