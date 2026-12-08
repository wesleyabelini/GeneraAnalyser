// Cliente da API local (FastAPI em 127.0.0.1:8000, via proxy do Vite).
import { getLang } from "./i18n";
export type Sample = "pai" | "mae" | "filho";
export const FAMILY: Sample[] = ["pai", "mae", "filho"];
export type Profile = Sample | "compare";
export type QC = "confiável" | "confirmar" | "artefato provável" | null;

export interface Links { [source: string]: string }

export interface Variant {
  id: number;
  rsid: string | null;
  chrom: string;
  pos: number;
  ref: string;
  alt: string;
  gene: string | null;
  genes: string;
  clinvar_id: number;
  clnsig: string;
  clnsigconf: string;
  sig_class: string;
  review_status: string;
  stars: number;
  conditions: string;
  consequence: string;
  variant_type: string;
  hgvs: string;
  af_exac: number | null;
  af_tgp: number | null;
  rare: number;
  eoad_gene: string | null;
  pai_probe: string | null; pai_gt: string | null; pai_dosage: number | null; pai_zyg: string | null; pai_note: string | null; pai_qc: QC;
  mae_probe: string | null; mae_gt: string | null; mae_dosage: number | null; mae_zyg: string | null; mae_note: string | null; mae_qc: QC;
  filho_probe: string | null; filho_gt: string | null; filho_dosage: number | null; filho_zyg: string | null; filho_note: string | null; filho_qc: QC;
  inheritance: string;
  /** rótulo de origem em português (chave estável, não traduzida); `inheritance` é o texto exibido */
  inheritance_key: string;
  qc_note: string;
  links: Links;
  pgx?: PgxRow[];
  metabolism?: MetabRow[];
}

export interface PgxRow {
  annotation_id: number;
  rsid: string;
  gene: string;
  level: string;
  score: number;
  category: string;
  drugs: string;
  phenotypes: string;
  url: string;
  genotypes: string;
  pai_gt: string | null; pai_text: string | null; pai_note: string;
  mae_gt: string | null; mae_text: string | null; mae_note: string;
  filho_gt: string | null; filho_text: string | null; filho_note: string;
  links?: Links;
}

export interface MetabRow {
  rsid: string; gene: string; category: string; name: string; trait: string;
  ref: string; effect: string; interp: string[]; allele_check: string;
  pai_gt: string | null; pai_dosage: number | null; pai_text: string | null; pai_note: string;
  mae_gt: string | null; mae_dosage: number | null; mae_text: string | null; mae_note: string;
  filho_gt: string | null; filho_dosage: number | null; filho_text: string | null; filho_note: string;
  links: Links;
}

/** Painel definido em panels/*.yaml. */
export interface PanelMeta {
  id: string; kind: "markers" | "genes"; ord: number; tab: string; tab_label: string; icon: string | null;
  title: string; description: string; disclaimer: string | null; version: string | null;
  source_label: string | null; source_url: string | null; file: string; n_items: number;
}
export type Evidence = "forte" | "moderada" | "fraca";
export interface MarkerItem extends MetabRow { panel: string; evidence: Evidence; source_label: string | null; source_url: string | null }
export type GeneLevel = "achado" | "portador" | "artefato" | "nada";
export interface GeneCall { id: number; rsid: string | null; dosage: number; qc: QC; gt: string }
export interface GeneItem {
  panel: string; gene: string; refseq_symbol: string | null; category: string; condition: string;
  inheritance: "AD" | "AR" | "SD" | "XL"; report: string; note: string | null; limitation: string | null;
  chrom: string | null; start: number | null; end: number | null; transcript: string | null; clinvar_plp: number;
  family_note: string | null; links: Links;
  [k: string]: unknown; // <amostra>_probes, _probes_cds, _plp_covered, _level, _status, _calls
}
export type PanelData = PanelMeta & { family: Sample[] } & (
  { kind: "markers"; items: MarkerItem[] } | { kind: "genes"; items: GeneItem[] }
);

export interface Band { chrom: string; start: number; end: number; name: string; stain: string }
export interface Bin { start: number; end: number; pai?: number; mae?: number; filho?: number; pai_plp?: number; mae_plp?: number; filho_plp?: number; annotated?: number }
export interface Gene { symbol: string; chrom: string; start: number; end: number; strand: string; n_variants?: number }

/** Acrescenta ?lang= (o servidor traduz os textos gerados quando lang=en). */
export const withLang = (url: string) => `${url}${url.includes("?") ? "&" : "?"}lang=${getLang()}`;

async function get<T>(url: string, params?: Record<string, string | number | boolean | undefined | null>): Promise<T> {
  const qs = new URLSearchParams(Object.entries(params ?? {}).filter(([, v]) => v !== undefined && v !== null && v !== "").map(([k, v]) => [k, String(v)]));
  qs.set("lang", getLang());
  const r = await fetch(`${url}?${qs}`);
  if (!r.ok) throw new Error(`${r.status}: ${(await r.text()).slice(0, 200)}`);
  return r.json();
}

export const api = {
  summary: () => get<any>("/api/summary"),
  ideogram: (include_artifacts: boolean) => get<{ bands: Band[]; bin_size: number; bins: Record<string, Bin[]> }>("/api/ideogram", { include_artifacts }),
  region: (chrom: string, start: number, end: number, include_artifacts: boolean) =>
    get<{ genes: Gene[]; variants: Variant[] }>("/api/region", { chrom, start, end, include_artifacts }),
  variants: (p: Record<string, string | number | boolean | undefined>) => get<{ total: number; items: Variant[] }>("/api/variants", p),
  variant: (id: number) => get<Variant & { same_site: any[] }>(`/api/variant/${id}`),
  snp: (rsid: string) => get<any>(`/api/snp/${encodeURIComponent(rsid)}`),
  eoad: () => get<any>("/api/eoad"),
  pgx: (levels: string, q?: string) => get<{ total: number; items: PgxRow[] }>("/api/pgx", { levels, q }),
  metabolism: () => get<{ items: MetabRow[] }>("/api/metabolism"),
  panels: () => get<PanelMeta[]>("/api/panels"),
  panel: (id: string) => get<PanelData>(`/api/panels/${encodeURIComponent(id)}`),
  code: (name: string) => get<CodeRef>(`/api/learn/code/${encodeURIComponent(name)}`),
  inheritance: (include_artifacts: boolean) => get<any>("/api/inheritance", { include_artifacts }),
  llmStatus: () => get<{ online: boolean; models: string[]; default: string | null; url: string }>("/api/llm/status"),
  // trilha de aprendizado
  traceVariant: (id: number) => get<VariantTrace>(`/api/learn/trace/variant/${id}`),
  traceApoe: () => get<ApoeTrace>("/api/learn/trace/apoe"),
  schema: () => get<SchemaTable[]>("/api/learn/schema"),
  sql: (sql: string) => post<SqlResult>("/api/learn/sql", { sql }),
  exercises: () => get<Exercise[]>("/api/learn/exercises"),
  check: (id: string, sql: string) => post<CheckResult>("/api/learn/check", { id, sql }),
  solution: (id: string) => get<{ sql: string; explanation: string }>(`/api/learn/exercises/${id}/solution`),
  notebooks: () => get<{ file: string; title: string; description: string }[]>("/api/learn/notebooks"),
};

async function post<T>(url: string, body: unknown): Promise<T> {
  const r = await fetch(withLang(url), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok) {
    const t = await r.text();
    let msg = t;
    try { msg = JSON.parse(t).detail ?? t; } catch { /* texto puro */ }
    throw new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
  }
  return r.json();
}

// ---- tipos da trilha de aprendizado ----
export interface TraceStep {
  title: string;
  text: string;
  data: { label: string; value: string; highlight?: boolean }[];
  code: string | null;
  status: "ok" | "warn" | "stop" | "info";
}
export interface CodeRef { name: string; file: string; line: number; source: string }
export interface VariantTrace {
  variant: { id: number; rsid: string | null; gene: string | null };
  samples: { sample: Sample; steps: TraceStep[] }[];
  shared: TraceStep[];
  code: Record<string, CodeRef>;
}
export interface ApoeTrace {
  table: { rs429358: string; rs7412: string; haplotipo: string }[];
  samples: { sample: Sample; steps: TraceStep[] }[];
  code: Record<string, CodeRef>;
}
export interface SchemaTable { name: string; rows: number; comment: string; columns: { name: string; type: string; comment: string }[] }
export interface SqlResult { columns: string[]; rows: unknown[][]; truncated: boolean; ms: number }
export interface Exercise { id: string; level: string; topic: string; title: string; question: string; hint: string; tables: string[] }
export interface CheckResult { correct: boolean; message: string; result: SqlResult; expected_rows: number; expected_columns: string[] }

/** POST com resposta em streaming de texto; chama onToken a cada pedaço. */
export async function streamPost(
  url: string,
  body: unknown,
  onToken: (t: string) => void,
  signal?: AbortSignal,
): Promise<Headers> {
  const r = await fetch(withLang(url), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal });
  if (!r.ok || !r.body) throw new Error(`${r.status}: ${await r.text()}`);
  const reader = r.body.getReader();
  const dec = new TextDecoder();
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    onToken(dec.decode(value, { stream: true }));
  }
  return r.headers;
}
