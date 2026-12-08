import { ExternalLink, Loader2, Star } from "lucide-react";
import type { ReactNode } from "react";
import type { Links, QC, Sample, Variant } from "../lib/api";
import { CLASS_META, QC_META, SAMPLE_COLOR, SAMPLE_LABEL, sv, zygLabel } from "../lib/format";
import { t } from "../lib/i18n";
import { Term } from "./Term";

/** Termo do glossário para o rótulo de zigosidade (mesma lógica de zygLabel, independente do idioma). */
function zygTerm(d: number | null, gt: string): string {
  if (d == null) return gt === "--" ? "callrate" : "genotipo";
  if (gt.length === 1) return d ? "hemizigoto" : "genotipo";
  return d === 1 ? "heterozigoto" : d === 0 || d === 2 ? "homozigoto" : "genotipo";
}

export function SigBadge({ cls, text }: { cls: string; text?: string }) {
  const m = CLASS_META[cls] ?? CLASS_META.other;
  return <span className={`chip ${m.cls}`} title={text}>{m.label}</span>;
}

export function QcBadge({ qc }: { qc: QC }) {
  if (!qc) return null;
  const m = QC_META[qc];
  return <span className={`chip ${m.cls}`} title={m.hint}>{m.label}</span>;
}

export function Stars({ n }: { n: number }) {
  return (
    <span className="inline-flex" title={t(`${n}/4 estrelas de revisão ClinVar`, `${n}/4 ClinVar review stars`)}>
      {[0, 1, 2, 3].map((i) => (
        <Star key={i} size={11} className={i < n ? "fill-amber-400 text-amber-400" : "text-slate-700"} />
      ))}
    </span>
  );
}

/** Genótipo de uma amostra com destaque do(s) alelo(s) ALT. */
export function Genotype({ v, s, compact }: { v: Variant; s: Sample; compact?: boolean }) {
  const gt: string | null = sv(v, s, "gt");
  const d: number | null = sv(v, s, "dosage");
  const qc: QC = sv(v, s, "qc");
  if (gt == null) return <span className="text-xs text-slate-600">{t("não coberto", "not covered")}</span>;
  const letters = gt.split("");
  const alt = v.alt.length === 1 ? v.alt : v.ref.length > v.alt.length ? "D" : "I";
  return (
    <span className="inline-flex flex-col gap-0.5">
      <span className="inline-flex items-center gap-1.5">
        <span className="font-mono text-sm tracking-wider">
          {letters.map((l, i) => (
            <span key={i} className={d && l === alt ? "font-bold text-rose-300" : "text-slate-300"}>{l}</span>
          ))}
        </span>
        {!compact && <QcBadge qc={qc} />}
      </span>
      {!compact && <span className="text-[11px] text-slate-500"><Term k={zygTerm(d, gt)}>{zygLabel(d, gt)}</Term></span>}
    </span>
  );
}

export function SampleTag({ s }: { s: Sample }) {
  return <span className={`text-xs font-semibold ${SAMPLE_COLOR[s]}`}>{SAMPLE_LABEL[s]}</span>;
}

export function LinkBar({ links }: { links: Links }) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {Object.entries(links).map(([k, url]) => (
        <a key={k} href={url} target="_blank" rel="noreferrer noopener"
          className="inline-flex items-center gap-1 rounded-md border border-slate-700 px-2 py-1 text-xs text-slate-300 hover:border-indigo-500 hover:text-indigo-300">
          {k} <ExternalLink size={11} />
        </a>
      ))}
    </div>
  );
}

export function Spinner({ label }: { label?: string }) {
  return (
    <div className="flex items-center gap-2 p-6 text-sm text-slate-400">
      <Loader2 size={16} className="animate-spin" /> {label ?? t("Carregando…", "Loading…")}
    </div>
  );
}

export function Stat({ label, value, sub, accent }: { label: ReactNode; value: ReactNode; sub?: ReactNode; accent?: string }) {
  return (
    <div className="card p-4">
      <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">{label}</div>
      <div className={`mt-1 text-2xl font-semibold ${accent ?? "text-slate-100"}`}>{value}</div>
      {sub && <div className="mt-1 text-xs text-slate-400">{sub}</div>}
    </div>
  );
}

export function SectionTitle({ icon, title, children }: { icon?: ReactNode; title: string; children?: ReactNode }) {
  return (
    <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
      <h2 className="flex items-center gap-2 text-base font-semibold text-slate-100">{icon}{title}</h2>
      <div className="flex flex-wrap items-center gap-2">{children}</div>
    </div>
  );
}

export function Callout({ tone = "info", children }: { tone?: "info" | "warn"; children: ReactNode }) {
  const c = tone === "warn" ? "border-amber-500/30 bg-amber-500/5 text-amber-200" : "border-indigo-500/30 bg-indigo-500/5 text-indigo-200";
  return <div className={`rounded-lg border px-3 py-2 text-xs leading-relaxed ${c}`}>{children}</div>;
}
