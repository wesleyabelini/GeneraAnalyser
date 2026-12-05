import type { Profile, Sample } from "./api";

export const CLASS_META: Record<string, { label: string; cls: string; dot: string }> = {
  pathogenic: { label: "Patogênica", cls: "bg-red-500/15 text-red-300 ring-red-500/30", dot: "bg-red-500" },
  likely_pathogenic: { label: "Prov. patogênica", cls: "bg-orange-500/15 text-orange-300 ring-orange-500/30", dot: "bg-orange-500" },
  conflicting_pathogenic: { label: "Conflitante (P)", cls: "bg-amber-500/15 text-amber-300 ring-amber-500/30", dot: "bg-amber-500" },
  risk_factor: { label: "Fator de risco", cls: "bg-yellow-500/15 text-yellow-200 ring-yellow-500/30", dot: "bg-yellow-400" },
  drug_response: { label: "Resposta a fármaco", cls: "bg-violet-500/15 text-violet-300 ring-violet-500/30", dot: "bg-violet-500" },
  protective: { label: "Protetora", cls: "bg-emerald-500/15 text-emerald-300 ring-emerald-500/30", dot: "bg-emerald-500" },
  association: { label: "Associação", cls: "bg-sky-500/15 text-sky-300 ring-sky-500/30", dot: "bg-sky-500" },
  conflicting: { label: "Conflitante", cls: "bg-slate-500/15 text-slate-300 ring-slate-500/30", dot: "bg-slate-400" },
  vus: { label: "Incerta (VUS)", cls: "bg-slate-500/15 text-slate-300 ring-slate-500/30", dot: "bg-slate-400" },
  benign: { label: "Benigna", cls: "bg-slate-600/15 text-slate-400 ring-slate-600/30", dot: "bg-slate-500" },
  other: { label: "Outra", cls: "bg-slate-600/15 text-slate-400 ring-slate-600/30", dot: "bg-slate-500" },
};

export const QC_META: Record<string, { label: string; cls: string; hint: string }> = {
  "confiável": { label: "confiável", cls: "text-emerald-300 bg-emerald-500/10 ring-emerald-500/30", hint: "Chamada consistente; variante comum ou bem caracterizada." },
  confirmar: { label: "confirmar", cls: "text-amber-300 bg-amber-500/10 ring-amber-500/30", hint: "Variante rara chamada por microarranjo — precisa de confirmação por Sanger/NGS clínico." },
  "artefato provável": { label: "artefato", cls: "text-slate-400 bg-slate-500/10 ring-slate-500/30 line-through", hint: "Padrão incompatível com biologia (homozigoto raro, X heterozigoto em XY, inconsistência mendeliana, codificação I/D)." },
};

// Cores fixas por pessoa: pai = cyan, mãe = lime, filho = fuchsia, comparativo = indigo.
export const SAMPLE_LABEL: Record<Sample, string> = { pai: "Pai", mae: "Mãe", filho: "Filho" };
export const SAMPLE_COLOR: Record<Sample, string> = { pai: "text-cyan-300", mae: "text-lime-300", filho: "text-fuchsia-300" };
export const SAMPLE_FILL: Record<Sample, string> = { pai: "#22d3ee", mae: "#a3e635", filho: "#e879f9" };
export const PROFILE_BG: Record<Profile, string> = { pai: "bg-cyan-600", mae: "bg-lime-600", filho: "bg-fuchsia-600", compare: "bg-indigo-600" };

/** Lê o campo por amostra, ex.: sv(v, "pai", "gt") -> v.pai_gt */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export const sv = (v: any, s: Sample, field: string): any => v?.[`${s}_${field}`];

/** Amostras exibidas para um perfil; `family` = quem foi carregado no banco (a mãe é opcional). */
export const samplesFor = (p: Profile, family: Sample[]): Sample[] => (p === "compare" ? family : [p]);

export const fmtPos = (n: number) => n.toLocaleString("pt-BR");
export const fmtMb = (n: number) => `${(n / 1e6).toFixed(n < 1e7 ? 2 : 1)} Mb`;
export const pct = (x: number, d = 1) => `${(x * 100).toFixed(d)}%`;

export function zygLabel(d: number | null | undefined, gt: string | null | undefined) {
  if (gt == null) return "não coberto";
  if (d == null) return gt === "--" ? "sem chamada" : "—";
  if (gt.length === 1) return d ? "hemizigoto" : "ref.";
  return ["ref/ref", "heterozigoto", "homozigoto"][d] ?? "—";
}
