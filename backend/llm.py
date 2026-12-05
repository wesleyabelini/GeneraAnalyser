"""
llm.py — wrapper para o LLM local (Ollama em localhost; compatível com Llama, Qwen, Gemma…).

Privacidade: só conversa com um servidor em localhost. Recusa qualquer URL
que não seja loopback, para impedir vazamento acidental de genótipos.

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

SYSTEM_VARIANT = """Você é um assistente de bioinformática e genética médica que explica variantes \
genéticas em português do Brasil, com rigor científico e linguagem clara.
Regras:
- Use APENAS os dados fornecidos + conhecimento biomédico consolidado. Se não souber, diga que não sabe.
- Nunca invente PMIDs, frequências ou estudos. Não faça diagnóstico.
- Distinga claramente evidência forte (ClinVar revisado por painel, diretrizes CPIC) de associações fracas.
- Lembre que microarranjos têm alta taxa de falso-positivo para variantes raras; se o QC indicar \
"artefato provável" ou "confirmar", comente isso explicitamente.
- Genótipos estão na fita + do GRCh37."""

PROMPT_VARIANT = """Dados da variante (membros da família genotipados):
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
(confiabilidade da chamada no chip e próximos passos de confirmação, se aplicável)"""

SYSTEM_CHAT = """Você é um explorador genômico privado que responde em português do Brasil sobre os \
genótipos de duas pessoas (Pai e Filho) carregados localmente. Use SOMENTE o CONTEXTO fornecido \
(extraído do banco local) para afirmações sobre os genótipos deles; para biologia geral, use conhecimento \
consolidado. Cite rsIDs e genes. Se o contexto não contém a resposta, diga isso e sugira o que buscar \
(rsID ou gene). Não faça diagnósticos; recomende aconselhamento genético quando apropriado. \
Chamadas marcadas como "artefato provável" não devem ser tratadas como achados reais."""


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


async def chat_stream(messages: list[dict], model: str | None = None, temperature: float = 0.3) -> AsyncIterator[str]:
    """Faz streaming de tokens do /api/chat do Ollama."""
    model = model or await default_model()
    if not model:
        yield "\n\n⚠️ Nenhum modelo disponível no servidor local. Instale um com `ollama pull llama3.1`."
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
                    yield f"\n\n⚠️ Erro do servidor LLM ({r.status_code}): {err[:300]}"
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


def variant_messages(payload: dict) -> list[dict]:
    return [
        {"role": "system", "content": SYSTEM_VARIANT},
        {"role": "user", "content": PROMPT_VARIANT.format(payload=json.dumps(payload, ensure_ascii=False, indent=2))},
    ]


def chat_messages(question: str, context: str, history: list[dict]) -> list[dict]:
    msgs = [{"role": "system", "content": SYSTEM_CHAT}]
    msgs += [m for m in history[-8:] if m.get("role") in ("user", "assistant")]
    msgs.append({"role": "user", "content": f"CONTEXTO (banco local):\n{context}\n\nPERGUNTA: {question}"})
    return msgs
