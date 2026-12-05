"""
Definições curadas usadas pelo pipeline (coordenadas GRCh37/hg19, fita +).

Os alelos de efeito estão na FITA POSITIVA do GRCh37 (mesma convenção dos
arquivos do chip). O pipeline confere cada marcador contra REF/ALT do ClinVar
quando disponível e sinaliza qualquer inconsistência.
"""

# ---------------------------------------------------------------------------
# EOAD — Doença de Alzheimer de início precoce (autossômica dominante)
# ---------------------------------------------------------------------------
EOAD_GENES = {
    "PSEN1": {"chrom": "14", "start": 73_603_149, "end": 73_690_399, "transcript": "NM_000021"},
    "APP":   {"chrom": "21", "start": 27_252_861, "end": 27_543_138, "transcript": "NM_000484"},
    "PSEN2": {"chrom": "1",  "start": 227_058_272, "end": 227_083_805, "transcript": "NM_000447"},
    "APOE":  {"chrom": "19", "start": 45_409_039, "end": 45_412_650, "transcript": "NM_000041"},
}

APOE_SNPS = {"rs429358": ("19", 45_411_941), "rs7412": ("19", 45_412_079)}

# (alelo rs429358, alelo rs7412) na fita + -> isoforma
# ε2 = T/T, ε3 = T/C, ε4 = C/C  (rs429358 / rs7412)
APOE_HAPLOTYPES = {("T", "T"): "ε2", ("T", "C"): "ε3", ("C", "C"): "ε4", ("C", "T"): "ε1 (raro)"}

# Painéis de marcadores e de genes (metabolismo, características, ACMG SF, portador) ficam em
# panels/*.yaml na raiz do projeto — ver backend/panel_defs.py.

# Classes de significado clínico consideradas "relevantes" (base leve)
RELEVANT_CLASSES = {
    "pathogenic", "likely_pathogenic", "risk_factor", "drug_response",
    "protective", "association", "conflicting_pathogenic",
}

CLASS_LABELS = {
    "pathogenic": "Patogênica",
    "likely_pathogenic": "Provavelmente patogênica",
    "risk_factor": "Fator de risco",
    "drug_response": "Resposta a fármaco",
    "protective": "Protetora",
    "association": "Associação",
    "conflicting_pathogenic": "Conflitante (inclui patogênica)",
    "conflicting": "Conflitante",
    "vus": "Significado incerto",
    "benign": "Benigna / Prov. benigna",
    "other": "Outra",
}
