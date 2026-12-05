import { Bot, Send, Square, Trash2, User } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import Markdown from "react-markdown";
import { streamPost } from "../lib/api";
import { useStore } from "../lib/store";

interface Msg { role: "user" | "assistant"; content: string; sources?: string }

const SUGGESTIONS = [
  "Qual o status de APOE e dos genes de Alzheimer precoce no pai e no filho?",
  "Quais variantes farmacogenômicas de nível 1A afetam o filho?",
  "Explique os resultados de MTHFR dos dois.",
  "Quais achados patogênicos precisam de confirmação clínica?",
  "O que o filho herdou do pai entre as variantes de risco?",
];

export function ChatPanel() {
  const { model } = useStore();
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const ctrl = useRef<AbortController | null>(null);
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => end.current?.scrollIntoView({ behavior: "smooth" }), [msgs]);

  const send = async (text: string) => {
    if (!text.trim() || busy) return;
    const history = msgs.map(({ role, content }) => ({ role, content }));
    setMsgs((m) => [...m, { role: "user", content: text }, { role: "assistant", content: "" }]);
    setInput("");
    setBusy(true);
    ctrl.current = new AbortController();
    const append = (t: string) => setMsgs((m) => { const c = [...m]; c[c.length - 1] = { ...c[c.length - 1], content: c[c.length - 1].content + t }; return c; });
    try {
      const h = await streamPost("/api/llm/chat", { question: text, history, model }, append, ctrl.current.signal);
      const src = h.get("X-Context-Sources");
      if (src) setMsgs((m) => { const c = [...m]; c[c.length - 1] = { ...c[c.length - 1], sources: src }; return c; });
    } catch (e: any) {
      if (e.name !== "AbortError") append(`\n\n⚠️ ${e.message}`);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="card flex h-[calc(100vh-170px)] flex-col">
      <div className="flex items-center justify-between border-b border-slate-800 px-4 py-2">
        <div className="text-sm text-slate-400">Explorador em linguagem natural · RAG sobre o banco local · LLM em localhost {model && <b className="text-slate-300">({model})</b>}</div>
        <button className="btn-ghost" onClick={() => setMsgs([])}><Trash2 size={14} /> Limpar</button>
      </div>
      <div className="flex-1 space-y-4 overflow-y-auto p-4">
        {msgs.length === 0 && (
          <div className="mx-auto max-w-2xl pt-8 text-center">
            <Bot size={34} className="mx-auto text-indigo-400" />
            <p className="mt-2 text-sm text-slate-400">Pergunte sobre genes, rsIDs, fármacos ou herança. O contexto é extraído do SQLite local e enviado apenas ao modelo em localhost.</p>
            <div className="mt-4 flex flex-wrap justify-center gap-2">
              {SUGGESTIONS.map((s) => <button key={s} onClick={() => send(s)} className="rounded-lg border border-slate-700 px-3 py-1.5 text-left text-xs text-slate-300 hover:border-indigo-500">{s}</button>)}
            </div>
          </div>
        )}
        {msgs.map((m, i) => (
          <div key={i} className={`flex gap-3 ${m.role === "user" ? "justify-end" : ""}`}>
            {m.role === "assistant" && <Bot size={20} className="mt-1 shrink-0 text-indigo-400" />}
            <div className={`max-w-[80%] rounded-xl px-4 py-2 ${m.role === "user" ? "bg-indigo-600/30 text-slate-100" : "bg-slate-900"}`}>
              {m.role === "assistant" ? (
                <div className="prose-llm">{m.content ? <Markdown>{m.content}</Markdown> : <p className="animate-pulse">Consultando o banco e o modelo local…</p>}</div>
              ) : <p className="text-sm">{m.content}</p>}
              {m.sources && <div className="mt-1 text-[11px] text-slate-500">contexto: {m.sources.split(",").join(" · ")}</div>}
            </div>
            {m.role === "user" && <User size={20} className="mt-1 shrink-0 text-slate-400" />}
          </div>
        ))}
        <div ref={end} />
      </div>
      <form className="flex gap-2 border-t border-slate-800 p-3" onSubmit={(e) => { e.preventDefault(); send(input); }}>
        <input className="input flex-1" placeholder="Ex.: o filho tem variantes em CYP2C19? (cite genes ou rsIDs para melhor contexto)" value={input} onChange={(e) => setInput(e.target.value)} />
        {busy ? <button type="button" className="btn-ghost" onClick={() => ctrl.current?.abort()}><Square size={14} /> Parar</button>
          : <button className="btn-primary" type="submit"><Send size={14} /> Enviar</button>}
      </form>
    </div>
  );
}
