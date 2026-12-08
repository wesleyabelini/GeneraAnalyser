import { Code2, ListChecks } from "lucide-react";
import { useState } from "react";
import { CodeBlock } from "../components/HowComputed";
import { Term } from "../components/Term";
import { Callout, LinkBar, SampleTag, SectionTitle, Spinner } from "../components/ui";
import { api, type Evidence, type MarkerItem, type Sample } from "../lib/api";
import { sv } from "../lib/format";
import { t } from "../lib/i18n";
import { useStore } from "../lib/store";
import { useAsync } from "../lib/useAsync";

// As chaves (forte/moderada/fraca) vêm do YAML e não são traduzidas; só os rótulos.
export const EVIDENCE_META: Record<Evidence, { label: string; short: string; cls: string }> = {
  forte: { get label() { return t("evidência forte", "strong evidence"); }, get short() { return t("forte", "strong"); }, cls: "bg-emerald-500/10 text-emerald-300 ring-emerald-500/30" },
  moderada: { get label() { return t("evidência moderada", "moderate evidence"); }, get short() { return t("moderada", "moderate"); }, cls: "bg-amber-500/10 text-amber-300 ring-amber-500/30" },
  fraca: { get label() { return t("evidência fraca", "weak evidence"); }, get short() { return t("fraca", "weak"); }, cls: "bg-slate-500/10 text-slate-400 ring-slate-500/30" },
};

/** Painel de marcadores definido em panels/<arquivo>.yaml (kind: markers). */
export function MarkerPanel({ id }: { id: string }) {
  const { shown, openRsid } = useStore();
  const { data, loading, error } = useAsync(() => api.panel(id), [id]);
  const [minEv, setMinEv] = useState<Evidence>("fraca");
  if (loading) return <Spinner />;
  if (error || !data || data.kind !== "markers") return <div className="text-red-300">{error}</div>;
  const order: Evidence[] = ["forte", "moderada", "fraca"];
  const items = data.items.filter((m) => order.indexOf(m.evidence) <= order.indexOf(minEv));
  const cats = [...new Set(items.map((m) => m.category))];
  return (
    <div className="space-y-4">
      <Callout>
        {data.description}
        {data.disclaimer && <> {data.disclaimer}</>}
        <span className="mt-1 block text-xs text-slate-400">
          {t("Definido em", "Defined in")} <code className="text-slate-300">panels/{data.file}</code> · {t("fonte", "source")}:{" "}
          {data.source_url ? <a className="text-indigo-300 hover:underline" href={data.source_url} target="_blank" rel="noreferrer">{data.source_label}</a> : data.source_label}
        </span>
      </Callout>
      <div className="flex flex-wrap items-center gap-2 text-xs text-slate-400">
        <span><Term k="evidencia">{t("Nível de evidência", "Minimum evidence")}</Term> {t("mínimo", "level")}:</span>
        <div className="flex rounded-lg border border-slate-700 p-0.5">
          {order.map((e) => (
            <button key={e} onClick={() => setMinEv(e)}
              className={`rounded-md px-2.5 py-1 font-semibold ${minEv === e ? "bg-indigo-600 text-white" : "text-slate-400 hover:text-slate-200"}`}>{EVIDENCE_META[e].short}</button>
          ))}
        </div>
        <span>{items.length} {t("de", "of")} {data.items.length} {t("marcadores", "markers")}</span>
        <CodeToggle names={["marker_call", "allele_check"]} />
      </div>
      {cats.map((c) => (
        <section key={c} className="card p-4">
          <SectionTitle icon={<ListChecks size={17} className="text-indigo-400" />} title={c} />
          <div className="grid gap-3 lg:grid-cols-2">
            {items.filter((m) => m.category === c).map((m) => <MarkerCard key={m.rsid} m={m} samples={shown} onRs={openRsid} />)}
          </div>
        </section>
      ))}
    </div>
  );
}

function Dose({ d }: { d: number | null }) {
  return (
    <span className="inline-flex gap-0.5" title={d == null ? t("sem dado", "no data") : t(`${d} cópia(s) do alelo de efeito`, `${d} cop${d === 1 ? "y" : "ies"} of the effect allele`)}>
      {[0, 1].map((i) => <span key={i} className={`h-2.5 w-2.5 rounded-full ${d == null ? "bg-slate-800" : i < d ? "bg-amber-400" : "bg-slate-600"}`} />)}
    </span>
  );
}

function MarkerCard({ m, samples, onRs }: { m: MarkerItem; samples: Sample[]; onRs: (rs: string) => void }) {
  const ev = EVIDENCE_META[m.evidence];
  return (
    <div className="rounded-lg border border-slate-800 bg-slate-900/70 p-3">
      <div className="flex items-baseline justify-between gap-2">
        <div className="font-semibold text-slate-100">{m.name}</div>
        <div className="flex items-center gap-2">
          {ev && <span className={`chip ${ev.cls}`}>{ev.label}</span>}
          <button onClick={() => onRs(m.rsid)} className="font-mono text-xs text-indigo-300 hover:underline">{m.rsid}</button>
        </div>
      </div>
      <div className="text-xs text-slate-400">{m.trait} · {t("alelo de efeito", "effect allele")} <b className="font-mono text-amber-300">{m.effect}</b>
        {m.allele_check && <span className={m.allele_check.startsWith("ok") ? " text-emerald-400" : " text-rose-300"}> · {m.allele_check}</span>}</div>
      <div className="mt-2 space-y-1.5">
        {samples.map((s) => (
          <div key={s} className="flex items-start gap-2 text-xs">
            <span className="w-10 pt-0.5"><SampleTag s={s} /></span>
            <span className="w-8 pt-0.5 font-mono text-slate-200">{sv(m, s, "gt") ?? "—"}</span>
            <span className="pt-1"><Dose d={sv(m, s, "dosage")} /></span>
            <span className="flex-1 text-slate-300">{sv(m, s, "text") ?? (sv(m, s, "gt") ? "" : t("Não coberto pelo chip.", "Not covered by the chip."))}
              {sv(m, s, "note") && <span className="ml-1 text-amber-300/80">({sv(m, s, "note")})</span>}</span>
          </div>
        ))}
      </div>
      <div className="mt-2"><LinkBar links={m.links} /></div>
    </div>
  );
}

/** Botão "ver código" com as funções do pipeline usadas pelo painel. */
export function CodeToggle({ names }: { names: string[] }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="ml-auto">
      <button onClick={() => setOpen(!open)} className="inline-flex items-center gap-1 text-indigo-300 hover:text-indigo-200">
        <Code2 size={13} /> {open ? t("ocultar código", "hide code") : `${t("como é calculado", "how it is computed")}: ${names.map((n) => `${n}()`).join(", ")}`}
      </button>
      {open && <div className="fixed inset-x-4 bottom-4 z-40 max-h-[70vh] overflow-auto rounded-xl border border-slate-700 bg-slate-950 p-3 shadow-2xl md:left-auto md:w-[720px]">
        <div className="mb-2 flex justify-between text-xs text-slate-400"><span>{t("Código do pipeline", "Pipeline code")} (backend/process_genome.py)</span>
          <button onClick={() => setOpen(false)} className="text-slate-300 hover:text-white">{t("fechar", "close")}</button></div>
        {names.map((n) => <CodeFor key={n} name={n} />)}
      </div>}
    </div>
  );
}

function CodeFor({ name }: { name: string }) {
  const { data } = useAsync(() => api.code(name), [name]);
  return data ? <CodeBlock c={data} /> : <Spinner />;
}
