import { AlertTriangle, CheckCircle2, ChevronDown, ChevronRight, Code2, Footprints, OctagonX } from "lucide-react";
import { useState, type ReactNode } from "react";
import { api, type CodeRef, type Sample, type TraceStep } from "../lib/api";
import { SAMPLE_COLOR, SAMPLE_LABEL } from "../lib/format";
import { t } from "../lib/i18n";
import { useStore } from "../lib/store";
import { useAsync } from "../lib/useAsync";
import { Spinner } from "./ui";

/** Bloco recolhível "Como chegamos aqui" — passo a passo de uma variante. */
export function HowComputedVariant({ id }: { id: number }) {
  const [open, setOpen] = useState(false);
  return (
    <Collapsible open={open} setOpen={setOpen} title={t("Como chegamos aqui", "How we got here")} sub={t("do arquivo bruto até a dosagem, a herança e o QC", "from the raw file to dosage, inheritance and QC")}>
      {open && <VariantTraceBody id={id} />}
    </Collapsible>
  );
}

function VariantTraceBody({ id }: { id: number }) {
  const { data, loading, error } = useAsync(() => api.traceVariant(id), [id]);
  const { family } = useStore();
  const [sample, setSample] = useState<Sample>(family[0]);
  if (loading) return <Spinner label={t("Recalculando com o código do pipeline…", "Recomputing with the pipeline code…")} />;
  if (error || !data) return <div className="text-xs text-red-300">{error}</div>;
  const cur = data.samples.find((s) => s.sample === sample) ?? data.samples[0];
  return (
    <div className="space-y-3">
      <p className="text-xs text-slate-400">
        {t("Cada passo foi recalculado agora com as mesmas funções de ", "Each step was just recomputed with the same functions from ")}
        <code className="text-slate-300">backend/process_genome.py</code>
        {t(' que geraram o banco. Clique em "ver código" para ler a função.', ' that built the database. Click "view code" to read the function.')}
      </p>
      <SampleSwitch value={sample} onChange={setSample} />
      <Steps steps={cur.steps} code={data.code} />
      <div className="border-t border-slate-800 pt-3 text-[11px] font-semibold uppercase tracking-wider text-slate-500">{family.map((s) => SAMPLE_LABEL[s]).join(" × ")}</div>
      <Steps steps={data.shared} code={data.code} start={cur.steps.length + 1} />
    </div>
  );
}

/** Passo a passo do haplótipo APOE (usado no painel de Neurologia). */
export function HowComputedApoe() {
  const [open, setOpen] = useState(false);
  return (
    <Collapsible open={open} setOpen={setOpen} title={t("Como chegamos aqui", "How we got here")} sub={t("de dois SNPs ao haplótipo ε2/ε3/ε4", "from two SNPs to the ε2/ε3/ε4 haplotype")}>
      {open && <ApoeTraceBody />}
    </Collapsible>
  );
}

function ApoeTraceBody() {
  const { data, loading, error } = useAsync(() => api.traceApoe(), []);
  const { family } = useStore();
  const [sample, setSample] = useState<Sample>(family[0]);
  if (loading) return <Spinner />;
  if (error || !data) return <div className="text-xs text-red-300">{error}</div>;
  const cur = data.samples.find((s) => s.sample === sample) ?? data.samples[0];
  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_240px]">
      <div className="space-y-3">
        <SampleSwitch value={sample} onChange={setSample} />
        <Steps steps={cur.steps} code={data.code} />
      </div>
      <div>
        <div className="mb-1 text-[11px] font-semibold uppercase tracking-wider text-slate-500">{t("Tabela de haplótipos", "Haplotype table")}</div>
        <table className="w-full rounded-lg bg-slate-900 font-mono text-xs">
          <thead><tr className="text-slate-500"><th className="px-2 py-1 text-left">rs429358</th><th className="px-2 py-1 text-left">rs7412</th><th className="px-2 py-1 text-left">{t("alelo", "allele")}</th></tr></thead>
          <tbody>
            {data.table.map((r) => (
              <tr key={r.haplotipo} className="border-t border-slate-800"><td className="px-2 py-1">{r.rs429358}</td><td className="px-2 py-1">{r.rs7412}</td><td className="px-2 py-1 text-indigo-300">{r.haplotipo}</td></tr>
            ))}
          </tbody>
        </table>
        <p className="mt-2 text-[11px] leading-relaxed text-slate-500">
          {t("Cada cromossomo carrega uma letra de cada SNP. A combinação das duas letras num mesmo cromossomo é o haplótipo.",
            "Each chromosome carries one letter of each SNP. The combination of the two letters on the same chromosome is the haplotype.")}
        </p>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
function Collapsible({ open, setOpen, title, sub, children }: { open: boolean; setOpen: (b: boolean) => void; title: string; sub: string; children: ReactNode }) {
  return (
    <section className="rounded-xl border border-indigo-500/30 bg-indigo-500/[0.04]">
      <button onClick={() => setOpen(!open)} className="flex w-full items-center gap-2 px-3 py-2.5 text-left">
        <Footprints size={15} className="text-indigo-300" />
        <span className="text-sm font-semibold text-indigo-200">{title}</span>
        <span className="text-xs text-slate-500">{sub}</span>
        <span className="ml-auto text-slate-400">{open ? <ChevronDown size={16} /> : <ChevronRight size={16} />}</span>
      </button>
      {open && <div className="border-t border-indigo-500/20 p-3">{children}</div>}
    </section>
  );
}

function SampleSwitch({ value, onChange }: { value: Sample; onChange: (s: Sample) => void }) {
  const { family } = useStore();
  return (
    <div className="inline-flex rounded-lg border border-slate-700 p-0.5">
      {family.map((s) => (
        <button key={s} onClick={() => onChange(s)}
          className={`rounded-md px-3 py-1 text-xs font-semibold ${value === s ? `bg-slate-800 ${SAMPLE_COLOR[s]}` : "text-slate-500 hover:text-slate-300"}`}>
          {SAMPLE_LABEL[s]}
        </button>
      ))}
    </div>
  );
}

const STATUS_ICON = {
  ok: <CheckCircle2 size={14} className="text-emerald-400" />,
  info: <CheckCircle2 size={14} className="text-sky-400" />,
  warn: <AlertTriangle size={14} className="text-amber-400" />,
  stop: <OctagonX size={14} className="text-rose-400" />,
};

function Steps({ steps, code, start = 1 }: { steps: TraceStep[]; code: Record<string, CodeRef>; start?: number }) {
  return (
    <ol className="relative space-y-2 border-l border-slate-800 pl-4">
      {steps.map((st, i) => <Step key={i} n={start + i} st={st} code={st.code ? code[st.code] : undefined} />)}
    </ol>
  );
}

function Step({ n, st, code }: { n: number; st: TraceStep; code?: CodeRef }) {
  const [showCode, setShowCode] = useState(false);
  return (
    <li className="relative">
      <span className="absolute -left-[25px] top-0.5 flex h-[17px] w-[17px] items-center justify-center rounded-full bg-slate-950">{STATUS_ICON[st.status]}</span>
      <div className="text-sm font-medium text-slate-200"><span className="mr-1 text-slate-500">{n}.</span>{st.title}</div>
      <p className="mt-0.5 text-xs leading-relaxed text-slate-400">{st.text}</p>
      {st.data.length > 0 && (
        <div className="mt-1.5 overflow-x-auto rounded-md bg-slate-900 px-2 py-1.5 font-mono text-[11px]">
          {st.data.map((d, i) => (
            <div key={i} className={`flex gap-3 ${d.highlight ? "text-amber-200" : "text-slate-300"}`}>
              <span className="shrink-0 text-slate-500">{d.label}</span>
              <span className="whitespace-pre">{d.value}</span>
            </div>
          ))}
        </div>
      )}
      {code && (
        <div className="mt-1">
          <button onClick={() => setShowCode(!showCode)} className="inline-flex items-center gap-1 text-[11px] text-indigo-300 hover:text-indigo-200">
            <Code2 size={12} /> {showCode ? t("ocultar código", "hide code") : `${t("ver código", "view code")}: ${code.name}()`}
          </button>
          {showCode && <CodeBlock c={code} />}
        </div>
      )}
    </li>
  );
}

export function CodeBlock({ c }: { c: CodeRef }) {
  const lines = c.source.replace(/\n$/, "").split("\n");
  return (
    <div className="mt-1 overflow-hidden rounded-md border border-slate-800">
      <div className="bg-slate-900 px-2 py-1 font-mono text-[10px] text-slate-500">{c.file}:{c.line}</div>
      <pre className="max-h-80 overflow-auto bg-slate-950 py-1 text-[11px] leading-[1.45]">
        {lines.map((l, i) => (
          <div key={i} className="flex">
            <span className="w-10 shrink-0 select-none pr-2 text-right text-slate-600">{c.line + i}</span>
            <code className={l.trimStart().startsWith("#") || l.trimStart().startsWith('"""') ? "text-slate-500" : "text-slate-300"}>{l || " "}</code>
          </div>
        ))}
      </pre>
    </div>
  );
}
