import { Bot, Square } from "lucide-react";
import { useRef, useState } from "react";
import Markdown from "react-markdown";
import { streamPost } from "../lib/api";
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
      await streamPost("/api/llm/explain", { variant_id: variantId, rsid, model }, (t) => setText((x) => x + t), ctrl.current.signal);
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
          <Bot size={16} className="text-indigo-400" /> Síntese do LLM local
          {model && <span className="text-[11px] font-normal text-slate-500">({model})</span>}
        </div>
        {busy ? (
          <button className="btn-ghost" onClick={() => ctrl.current?.abort()}><Square size={14} /> Parar</button>
        ) : (
          <button className="btn-primary" onClick={run}><Bot size={14} /> {text ? "Gerar novamente" : "Consultar LLM"}</button>
        )}
      </div>
      {(text || busy) && (
        <div className="prose-llm mt-2 max-h-[48vh] overflow-y-auto border-t border-slate-800 pt-2">
          {text ? <Markdown>{text}</Markdown> : <p className="animate-pulse">Gerando no modelo local…</p>}
        </div>
      )}
      {!text && !busy && (
        <p className="mt-2 text-xs text-slate-500">
          Envia Gene, rsID, genótipos de Pai e Filho, anotação ClinVar e consequência ao servidor LLM em localhost. Nada sai da máquina.
          Respostas de modelos pequenos podem conter erros — sempre confira nas fontes.
        </p>
      )}
    </div>
  );
}
