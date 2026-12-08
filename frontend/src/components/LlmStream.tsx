import { Bot, Square } from "lucide-react";
import { useRef, useState } from "react";
import Markdown from "react-markdown";
import { streamPost } from "../lib/api";
import { t } from "../lib/i18n";
import { useStore } from "../lib/store";

/** Botão "Consultar LLM local" + resposta em streaming (Markdown). */
export function LlmExplain({ variantId, rsid }: { variantId?: number; rsid?: string }) {
  const { model } = useStore();
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const ctrl = useRef<AbortController | null>(null);

  const run = async () => {
    setText("");
    setBusy(true);
    ctrl.current = new AbortController();
    try {
      await streamPost("/api/llm/explain", { variant_id: variantId, rsid, model }, (chunk) => setText((x) => x + chunk), ctrl.current.signal);
    } catch (e: any) {
      if (e.name !== "AbortError") setText((x) => x + `\n\n⚠️ ${e.message}`);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="card p-3">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2 text-sm font-semibold text-slate-200">
          <Bot size={16} className="text-indigo-400" /> {t("Síntese do LLM local", "Local LLM summary")}
          {model && <span className="text-[11px] font-normal text-slate-500">({model})</span>}
        </div>
        {busy ? (
          <button className="btn-ghost" onClick={() => ctrl.current?.abort()}><Square size={14} /> {t("Parar", "Stop")}</button>
        ) : (
          <button className="btn-primary" onClick={run}><Bot size={14} /> {text ? t("Gerar novamente", "Regenerate") : t("Consultar LLM", "Ask the LLM")}</button>
        )}
      </div>
      {(text || busy) && (
        <div className="prose-llm mt-2 max-h-[48vh] overflow-y-auto border-t border-slate-800 pt-2">
          {text ? <Markdown>{text}</Markdown> : <p className="animate-pulse">{t("Gerando no modelo local…", "Generating with the local model…")}</p>}
        </div>
      )}
      {!text && !busy && (
        <p className="mt-2 text-xs text-slate-500">
          {t("Envia gene, rsID, genótipos da família, anotação ClinVar e consequência ao servidor LLM em localhost. Nada sai da máquina. Respostas de modelos pequenos podem conter erros — sempre confira nas fontes.",
            "Sends the gene, rsID, family genotypes, ClinVar annotation and consequence to the LLM server on localhost. Nothing leaves this machine. Answers from small models can contain errors — always check the sources.")}
        </p>
      )}
    </div>
  );
}
