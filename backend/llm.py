"""
llm.py — wrapper para o LLM local (Ollama em localhost; compatível com Llama, Qwen, Gemma…).

Privacidade: só conversa com um servidor em localhost. Recusa qualquer URL
que não seja loopback, para impedir vazamento acidental de genótipos.

Idiomas: os prompts existem em português (pt) e inglês (en); a resposta segue o idioma da interface.

Configuração (variáveis de ambiente):
    OLLAMA_URL   (padrão http://127.0.0.1:11434)
    LLM_MODEL    (padrão: primeiro modelo 'llama*' instalado, senão o primeiro disponível)
"""
from __future__ import annotations

import json
import os
from typing import AsyncIterator
from urllib.parse import urlparse

import httpx

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
_LOOPBACK = {"127.0.0.1", "localhost", "::1"}
if urlparse(OLLAMA_URL).hostname not in _LOOPBACK:
    raise RuntimeError(f"OLLAMA_URL precisa ser local (loopback); recebido {OLLAMA_URL!r}")

SYSTEM_VARIANT = {
    "pt": """Você é um assistente de bioinformática e genética médica que explica variantes \
genéticas em português do Brasil, com rigor científico e linguagem clara.
Regras:
- Use APENAS os dados fornecidos + conhecimento biomédico consolidado. Se não souber, diga que não sabe.
- Nunca invente PMIDs, frequências ou estudos. Não faça diagnóstico.
- Distinga claramente evidência forte (ClinVar revisado por painel, diretrizes CPIC) de associações fracas.
- Lembre que microarranjos têm alta taxa de falso-positivo para variantes raras; se o QC indicar \
"artefato provável" ou "confirmar", comente isso explicitamente.
- Genótipos estão na fita + do GRCh37.""",
    "en": """You are a bioinformatics and medical genetics assistant who explains genetic variants \
in English, with scientific rigor and plain language.
Rules:
- Use ONLY the data provided + well-established biomedical knowledge. If you don't know, say so.
- Never invent PMIDs, frequencies or studies. Do not diagnose.
- Clearly separate strong evidence (expert-panel-reviewed ClinVar, CPIC guidelines) from weak associations.
- Remember that genotyping arrays have a high false-positive rate for rare variants; if QC says \
"artefato provável" (likely artifact) or "confirmar" (needs confirmation), say so explicitly.
- Genotypes are on the GRCh37 + strand. Some values in the data are in Portuguese; translate them in your answer.""",
}

PROMPT_VARIANT = {
    "pt": """Dados da variante (membros da família genotipados):
{payload}

Escreva uma explicação com estas seções em Markdown:
### Mecanismo biológico
(função da proteína/gene e via biológica)
### Efeito funcional da troca
(o que a substituição/indel faz na proteína ou na regulação)
### Impacto na saúde ou resposta a fármacos
(interprete os genótipos de cada membro da família, a dosagem do alelo e a herança)
### Questões em aberto na literatura
(lacunas e linhas de pesquisa)
### Qualidade do dado
(confiabilidade da chamada no chip e próximos passos de confirmação, se aplicável)""",
    "en": """Variant data (genotyped family members):
{payload}

Write an explanation with these Markdown sections:
### Biological mechanism
(function of the protein/gene and biological pathway)
### Functional effect of the change
(what the substitution/indel does to the protein or to regulation)
### Impact on health or drug response
(interpret each family member's genotype, allele dosage and inheritance)
### Open questions in the literature
(gaps and lines of research)
### Data quality
(reliability of the chip call and next confirmation steps, if applicable)""",
}

SYSTEM_CHAT = {
    "pt": """Você é um explorador genômico privado que responde em português do Brasil sobre os \
genótipos dos membros de uma família (pai, mãe e/ou filho) carregados localmente. Use SOMENTE o CONTEXTO \
fornecido (extraído do banco local) para afirmações sobre os genótipos deles; para biologia geral, use \
conhecimento consolidado. Cite rsIDs e genes. Se o contexto não contém a resposta, diga isso e sugira o que \
buscar (rsID ou gene). Não faça diagnósticos; recomende aconselhamento genético quando apropriado. \
Chamadas marcadas como "artefato provável" não devem ser tratadas como achados reais.""",
    "en": """You are a private genome explorer that answers in English about the genotypes of a family's \
members (father, mother and/or child) loaded locally. Use ONLY the provided CONTEXT (extracted from the local \
database) for claims about their genotypes; for general biology, use well-established knowledge. Cite rsIDs \
and genes. If the context does not contain the answer, say so and suggest what to search for (rsID or gene). \
Do not diagnose; recommend genetic counseling when appropriate. Calls marked "artefato provável" (likely \
artifact) must not be treated as real findings. Some context values are in Portuguese; translate them.""",
}

MESSAGES = {
    "no_model": {"pt": "Nenhum modelo disponível no servidor local. Instale um com `ollama pull llama3.1`.",
                 "en": "No model available on the local server. Install one with `ollama pull llama3.1`."},
    "server_error": {"pt": "Erro do servidor LLM", "en": "LLM server error"},
}


def lang_of(lang: str | None) -> str:
    return "en" if lang == "en" else "pt"


async def list_models() -> list[str]:
    async with httpx.AsyncClient(timeout=5) as c:
        r = await c.get(f"{OLLAMA_URL}/api/tags")
        r.raise_for_status()
        return [m["name"] for m in r.json().get("models", []) if "embed" not in m["name"]]


async def default_model() -> str | None:
    env = os.environ.get("LLM_MODEL")
    if env:
        return env
    try:
        models = await list_models()
    except Exception:
        return None
    for m in models:
        if m.lower().startswith("llama"):
            return m
    return models[0] if models else None


async def status() -> dict:
    try:
        models = await list_models()
        return {"online": True, "url": OLLAMA_URL, "models": models, "default": await default_model()}
    except Exception as e:  # noqa: BLE001
        return {"online": False, "url": OLLAMA_URL, "models": [], "default": None, "error": str(e)}


async def chat_stream(messages: list[dict], model: str | None = None, temperature: float = 0.3,
                      lang: str = "pt") -> AsyncIterator[str]:
    """Faz streaming de tokens do /api/chat do Ollama."""
    lg = lang_of(lang)
    model = model or await default_model()
    if not model:
        yield f"\n\n⚠️ {MESSAGES['no_model'][lg]}"
        return
    body = {"model": model, "messages": messages, "stream": True, "think": False,
            "options": {"temperature": temperature, "num_ctx": 16384}}
    async with httpx.AsyncClient(timeout=httpx.Timeout(600, connect=5)) as c:
        for attempt in range(2):
            async with c.stream("POST", f"{OLLAMA_URL}/api/chat", json=body) as r:
                if r.status_code >= 400:
                    err = (await r.aread()).decode(errors="replace")
                    if attempt == 0 and "think" in err:
                        body.pop("think")  # modelo sem suporte a 'think'
                        continue
                    yield f"\n\n⚠️ {MESSAGES['server_error'][lg]} ({r.status_code}): {err[:300]}"
                    return
                async for line in r.aiter_lines():
                    if not line:
                        continue
                    msg = json.loads(line)
                    if msg.get("error"):
                        yield f"\n\n⚠️ {msg['error']}"
                        return
                    tok = msg.get("message", {}).get("content", "")
                    if tok:
                        yield tok
                    if msg.get("done"):
                        return
            return


def variant_messages(payload: dict, lang: str = "pt") -> list[dict]:
    lg = lang_of(lang)
    return [
        {"role": "system", "content": SYSTEM_VARIANT[lg]},
        {"role": "user", "content": PROMPT_VARIANT[lg].format(payload=json.dumps(payload, ensure_ascii=False, indent=2))},
    ]


def chat_messages(question: str, context: str, history: list[dict], lang: str = "pt") -> list[dict]:
    lg = lang_of(lang)
    msgs = [{"role": "system", "content": SYSTEM_CHAT[lg]}]
    msgs += [m for m in history[-8:] if m.get("role") in ("user", "assistant")]
    ctx_label, q_label = ("CONTEXT (local database)", "QUESTION") if lg == "en" else ("CONTEXTO (banco local)", "PERGUNTA")
    msgs.append({"role": "user", "content": f"{ctx_label}:\n{context}\n\n{q_label}: {question}"})
    return msgs
