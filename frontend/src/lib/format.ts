import type { Profile, Sample } from "./api";
import { locale, t } from "./i18n";

export const CLASS_META: Record<string, { label: string; cls: string; dot: string }> = {
  pathogenic: { get label() { return t("Patogênica", "Pathogenic"); }, cls: "bg-red-500/15 text-red-300 ring-red-500/30", dot: "bg-red-500" },
  likely_pathogenic: { get label() { return t("Prov. patogênica", "Likely pathogenic"); }, cls: "bg-orange-500/15 text-orange-300 ring-orange-500/30", dot: "bg-orange-500" },
  conflicting_pathogenic: { get label() { return t("Conflitante (P)", "Conflicting (P)"); }, cls: "bg-amber-500/15 text-amber-300 ring-amber-500/30", dot: "bg-amber-500" },
  risk_factor: { get label() { return t("Fator de risco", "Risk factor"); }, cls: "bg-yellow-500/15 text-yellow-200 ring-yellow-500/30", dot: "bg-yellow-400" },
  drug_response: { get label() { return t("Resposta a fármaco", "Drug response"); }, cls: "bg-violet-500/15 text-violet-300 ring-violet-500/30", dot: "bg-violet-500" },
  protective: { get label() { return t("Protetora", "Protective"); }, cls: "bg-emerald-500/15 text-emerald-300 ring-emerald-500/30", dot: "bg-emerald-500" },
  association: { get label() { return t("Associação", "Association"); }, cls: "bg-sky-500/15 text-sky-300 ring-sky-500/30", dot: "bg-sky-500" },
  conflicting: { get label() { return t("Conflitante", "Conflicting"); }, cls: "bg-slate-500/15 text-slate-300 ring-slate-500/30", dot: "bg-slate-400" },
  vus: { get label() { return t("Incerta (VUS)", "Uncertain (VUS)"); }, cls: "bg-slate-500/15 text-slate-300 ring-slate-500/30", dot: "bg-slate-400" },
  benign: { get label() { return t("Benigna", "Benign"); }, cls: "bg-slate-600/15 text-slate-400 ring-slate-600/30", dot: "bg-slate-500" },
  other: { get label() { return t("Outra", "Other"); }, cls: "bg-slate-600/15 text-slate-400 ring-slate-600/30", dot: "bg-slate-500" },
};

export const QC_META: Record<string, { label: string; cls: string; hint: string }> = {
  "confiável": { get label() { return t("confiável", "reliable"); }, cls: "text-emerald-300 bg-emerald-500/10 ring-emerald-500/30", get hint() { return t("Chamada consistente; variante comum ou bem caracterizada.", "Consistent call; common or well-characterized variant."); } },
  confirmar: { get label() { return t("confirmar", "confirm"); }, cls: "text-amber-300 bg-amber-500/10 ring-amber-500/30", get hint() { return t("Variante rara chamada por microarranjo — precisa de confirmação por Sanger/NGS clínico.", "Rare variant called by a genotyping array — needs confirmation by clinical Sanger/NGS."); } },
  "artefato provável": { get label() { return t("artefato", "artifact"); }, cls: "text-slate-400 bg-slate-500/10 ring-slate-500/30 line-through", get hint() { return t("Padrão incompatível com biologia (homozigoto raro, X heterozigoto em XY, inconsistência mendeliana, codificação I/D).", "Biologically implausible pattern (rare homozygote, heterozygous X in XY, Mendelian inconsistency, I/D coding)."); } },
};

// Cores fixas por pessoa: pai = cyan, mãe = lime, filho = fuchsia, comparativo = indigo.
export const SAMPLE_LABEL: Record<Sample, string> = {
  get pai() { return t("Pai", "Father"); }, get mae() { return t("Mãe", "Mother"); }, get filho() { return t("Filho", "Child"); },
};
export const SAMPLE_COLOR: Record<Sample, string> = { pai: "text-cyan-300", mae: "text-lime-300", filho: "text-fuchsia-300" };
export const SAMPLE_FILL: Record<Sample, string> = { pai: "#22d3ee", mae: "#a3e635", filho: "#e879f9" };
export const PROFILE_BG: Record<Profile, string> = { pai: "bg-cyan-600", mae: "bg-lime-600", filho: "bg-fuchsia-600", compare: "bg-indigo-600" };

/** Lê o campo por amostra, ex.: sv(v, "pai", "gt") -> v.pai_gt */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export const sv = (v: any, s: Sample, field: string): any => v?.[`${s}_${field}`];

/** Amostras exibidas para um perfil; `family` = quem foi carregado no banco (a mãe é opcional). */
export const samplesFor = (p: Profile, family: Sample[]): Sample[] => (p === "compare" ? family : [p]);

export const fmtPos = (n: number) => n.toLocaleString(locale());
export const fmtMb = (n: number) => `${(n / 1e6).toFixed(n < 1e7 ? 2 : 1)} Mb`;
export const pct = (x: number, d = 1) => `${(x * 100).toFixed(d)}%`;

export function zygLabel(d: number | null | undefined, gt: string | null | undefined) {
  if (gt == null) return t("não coberto", "not covered");
  if (d == null) return gt === "--" ? t("sem chamada", "no call") : "—";
  if (gt.length === 1) return d ? t("hemizigoto", "hemizygous") : "ref.";
  return ["ref/ref", t("heterozigoto", "heterozygous"), t("homozigoto", "homozygous")][d] ?? "—";
}
