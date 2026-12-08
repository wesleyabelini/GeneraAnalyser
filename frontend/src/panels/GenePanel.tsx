import { AlertTriangle, ChevronDown, ChevronRight, ShieldCheck, Users } from "lucide-react";
import { Fragment, useState } from "react";
import { Term } from "../components/Term";
import { Callout, LinkBar, QcBadge, SampleTag, SectionTitle, Spinner, Stat } from "../components/ui";
import { api, type GeneCall, type GeneItem, type GeneLevel, type PanelMeta, type Sample } from "../lib/api";
import { fmtPos, sv } from "../lib/format";
import { t } from "../lib/i18n";
import { useStore } from "../lib/store";
import { useAsync } from "../lib/useAsync";
import { CodeToggle } from "./MarkerPanel";

// Chaves de nível (achado/portador/artefato/nada) vêm do backend sem tradução; só os rótulos mudam.
const LEVEL_META: Record<GeneLevel, { label: string; cls: string }> = {
  achado: { get label() { return t("a confirmar", "to confirm"); }, cls: "bg-rose-500/15 text-rose-200 ring-rose-500/40" },
  portador: { get label() { return t("portador", "carrier"); }, cls: "bg-amber-500/15 text-amber-200 ring-amber-500/40" },
  artefato: { get label() { return t("só artefatos", "artifacts only"); }, cls: "bg-slate-600/15 text-slate-400 ring-slate-600/40" },
  nada: { get label() { return t("nada detectado", "nothing detected"); }, cls: "bg-transparent text-slate-500 ring-slate-700" },
};
const INHERIT_LABEL: Record<string, string> = {
  get AD() { return t("dominante", "dominant"); }, get AR() { return t("recessiva", "recessive"); },
  get SD() { return t("semidominante", "semidominant"); }, get XL() { return t("ligada ao X", "X-linked"); },
};

/** Aba que agrupa os painéis de genes (ACMG SF, portador…) com um seletor. */
export function GenesTab({ panels }: { panels: PanelMeta[] }) {
  const [cur, setCur] = useState(panels[0]?.id);
  return (
    <div className="space-y-4">
      {panels.length > 1 && (
        <div className="flex rounded-lg border border-slate-700 p-0.5 w-fit">
          {panels.map((p) => (
            <button key={p.id} onClick={() => setCur(p.id)}
              className={`rounded-md px-3 py-1.5 text-xs font-semibold ${cur === p.id ? "bg-indigo-600 text-white" : "text-slate-400 hover:text-slate-200"}`}>{p.title}</button>
          ))}
        </div>
      )}
      {cur && <GenePanel key={cur} id={cur} />}
    </div>
  );
}

export function GenePanel({ id }: { id: string }) {
  const { shown, showArtifacts } = useStore();
  const { data, loading, error } = useAsync(() => api.panel(id), [id]);
  const [cat, setCat] = useState<string | null>(null);
  const [onlyHits, setOnlyHits] = useState(false);
  const [open, setOpen] = useState<string | null>(null);
  if (loading) return <Spinner />;
  if (error || !data || data.kind !== "genes") return <div className="text-red-300">{error}</div>;
  const level = (g: GeneItem, s: Sample) => (sv(g, s, "level") ?? "nada") as GeneLevel;
  const relevant = (g: GeneItem) => shown.some((s) => ["achado", "portador"].includes(level(g, s)) || (showArtifacts && level(g, s) === "artefato"));
  const cats = [...new Set(data.items.map((g) => g.category))];
  const items = data.items.filter((g) => (!cat || g.category === cat) && (!onlyHits || relevant(g)));
  const blind = data.items.filter((g) => shown.every((s) => !(sv(g, s, "probes_cds") as number))).length;
  const familyNotes = data.items.filter((g) => g.family_note);

  return (
    <div className="space-y-4">
      <Callout tone="warn"><AlertTriangle size={13} className="mr-1 inline" />{data.disclaimer}</Callout>
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label={t("Genes no painel", "Genes in the panel")} value={data.items.length} sub={data.version ? `${t("versão", "version")} ${data.version}` : data.file} />
        <Stat label={<Term k="falsopositivo">{t("Sem nenhuma sonda codificante", "No coding probe at all")}</Term>} value={blind} accent="text-amber-300"
          sub={t("genes em que o chip não mede nenhuma base dos éxons codificantes", "genes where the chip does not measure a single base of the coding exons")} />
        {shown.map((s) => {
          const known = data.items.reduce((a, g) => a + g.clinvar_plp, 0);
          const cov = data.items.reduce((a, g) => a + ((sv(g, s, "plp_covered") as number) ?? 0), 0);
          const n = data.items.filter((g) => ["achado", "portador"].includes(level(g, s))).length;
          return (
            <Stat key={s} label={<><SampleTag s={s} /> · {t("P/LP do ClinVar cobertas", "ClinVar P/LP covered")}</>} value={`${(100 * cov / (known || 1)).toFixed(1)}%`}
              sub={t(`${fmtPos(cov)} de ${fmtPos(known)} variantes conhecidas · ${n} gene(s) com variante a confirmar/portador`, `${fmtPos(cov)} of ${fmtPos(known)} known variants · ${n} gene(s) with a to-confirm/carrier variant`)} />
          );
        })}
      </div>

      {familyNotes.length > 0 && (
        <Callout tone="warn"><Users size={13} className="mr-1 inline" /><b>{t("Família", "Family")}:</b>{" "}
          {familyNotes.map((g) => <span key={g.gene} className="mr-2"><b>{g.gene}</b> — {g.family_note}</span>)}
        </Callout>
      )}

      <section className="card p-4">
        <SectionTitle icon={<ShieldCheck size={17} className="text-indigo-400" />} title={data.title}>
          <label className="flex items-center gap-1.5 text-xs text-slate-400"><input type="checkbox" checked={onlyHits} onChange={(e) => setOnlyHits(e.target.checked)} /> {t("só genes com variante", "only genes with a variant")}</label>
          <CodeToggle names={["gene_status", "family_note"]} />
        </SectionTitle>
        <p className="mb-3 text-sm text-slate-300">{data.description}</p>
        <div className="mb-3 flex flex-wrap gap-1.5">
          <button onClick={() => setCat(null)} className={`chip ${!cat ? "bg-indigo-600 text-white ring-indigo-500" : "text-slate-400 ring-slate-700"}`}>{t("todas", "all")}</button>
          {cats.map((c) => (
            <button key={c} onClick={() => setCat(c)} className={`chip ${cat === c ? "bg-indigo-600 text-white ring-indigo-500" : "text-slate-300 ring-slate-700"}`}>{c}</button>
          ))}
        </div>
        <div className="overflow-x-auto rounded-lg border border-slate-800">
          <table className="w-full text-sm">
            <thead className="border-b border-slate-800 bg-slate-900/80">
              <tr>
                <th className="th">Gene</th>
                <th className="th min-w-[220px]">{t("Condição", "Condition")}</th>
                <th className="th"><Term k="mendel">{t("Herança", "Inheritance")}</Term></th>
                <th className="th">{t("Cobertura do chip (sondas em CDS · P/LP cobertas)", "Chip coverage (probes in CDS · P/LP covered)")}</th>
                {shown.map((s) => <th key={s} className="th"><SampleTag s={s} /></th>)}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {items.map((g) => (
                <Fragment key={g.gene}>
                  <tr className="cursor-pointer hover:bg-slate-800/40" onClick={() => setOpen(open === g.gene ? null : g.gene)}>
                    <td className="td font-semibold text-slate-100">
                      <span className="inline-flex items-center gap-1">{open === g.gene ? <ChevronDown size={13} /> : <ChevronRight size={13} />}{g.gene}</span>
                      {g.limitation && <span className="ml-1 text-amber-400" title={g.limitation}>⚠</span>}
                    </td>
                    <td className="td text-xs text-slate-300">{g.condition}<div className="text-[11px] text-slate-500">{g.category}</div></td>
                    <td className="td text-xs text-slate-400" title={g.report}>{INHERIT_LABEL[g.inheritance] ?? g.inheritance}</td>
                    <td className="td text-xs">
                      {shown.map((s) => <Coverage key={s} s={s} g={g} />)}
                    </td>
                    {shown.map((s) => {
                      const lv = level(g, s);
                      const m = LEVEL_META[lv === "artefato" && !showArtifacts ? "nada" : lv];
                      return <td key={s} className="td"><span className={`chip ${m.cls}`}>{m.label}</span></td>;
                    })}
                  </tr>
                  {open === g.gene && (
                    <tr className="bg-slate-900/50">
                      <td colSpan={4 + shown.length} className="px-4 py-3"><GeneDetail g={g} samples={shown} /></td>
                    </tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-2 text-[11px] text-slate-500">
          {t(
            '"a confirmar" = variante P/LP que, pela regra do gene, seria relatada; em chip, a maioria das variantes raras é falso-positivo. "portador" = uma cópia num gene recessivo (ou portadora no X). "só artefatos" aparece com "mostrar artefatos" ligado. Clique num gene para ver as chamadas.',
            '"to confirm" = P/LP variant that would be reported under the gene\'s rule; on a chip, most rare variants are false positives. "carrier" = one copy in a recessive gene (or a female carrier on X). "artifacts only" appears when "show artifacts" is on. Click a gene to see the calls.',
          )}
        </p>
      </section>
    </div>
  );
}

function Coverage({ s, g }: { s: Sample; g: GeneItem }) {
  const cov = (sv(g, s, "plp_covered") as number) ?? 0;
  const pct = g.clinvar_plp ? cov / g.clinvar_plp : 0;
  return (
    <div className="flex items-center gap-2 py-0.5">
      <span className="w-10"><SampleTag s={s} /></span>
      <span className="w-12 text-right font-mono text-slate-300" title={t("sondas do chip nos éxons codificantes", "chip probes in the coding exons")}>{(sv(g, s, "probes_cds") as number) ?? "—"}</span>
      <span className="h-1.5 w-20 overflow-hidden rounded-full bg-slate-800"><span className="block h-full bg-emerald-500" style={{ width: `${Math.max(pct > 0 ? 3 : 0, 100 * pct)}%` }} /></span>
      <span className="font-mono text-slate-400">{cov}/{g.clinvar_plp}</span>
    </div>
  );
}

function GeneDetail({ g, samples }: { g: GeneItem; samples: Sample[] }) {
  const { openVariant, showArtifacts } = useStore();
  return (
    <div className="space-y-2 text-xs">
      {g.note && <p className="text-slate-300"><b>{t("Regra ACMG", "ACMG rule")}:</b> {g.note}</p>}
      {g.limitation && <p className="text-amber-200"><b>{t("Ponto cego do chip", "Chip blind spot")}:</b> {g.limitation}</p>}
      {g.family_note && <p className="text-rose-200"><b>{t("Família", "Family")}:</b> {g.family_note}</p>}
      {g.chrom && <p className="text-slate-500">chr{g.chrom}:{fmtPos(g.start ?? 0)}–{fmtPos(g.end ?? 0)} · {t("transcrito", "transcript")} {g.transcript}</p>}
      {samples.map((s) => {
        const calls = (sv(g, s, "calls") as GeneCall[]) ?? [];
        const vis = calls.filter((c) => showArtifacts || c.qc !== "artefato provável");
        return (
          <div key={s} className="rounded-md bg-slate-950/60 p-2">
            <div className="flex items-center gap-2"><SampleTag s={s} /><span className="text-slate-300">{sv(g, s, "status") as string}</span></div>
            {vis.length > 0 && (
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {vis.map((c) => (
                  <button key={c.id} onClick={() => openVariant(c.id)} className="chip bg-slate-800 text-slate-200 ring-slate-700 hover:ring-indigo-500">
                    <span className="font-mono">{c.rsid ?? `#${c.id}`}</span> <span className="font-mono text-slate-400">{c.gt}</span> <QcBadge qc={c.qc} />
                  </button>
                ))}
              </div>
            )}
            {calls.length > vis.length && <div className="mt-1 text-slate-500">{t(`${calls.length - vis.length} chamada(s) "artefato provável" oculta(s).`, `${calls.length - vis.length} "likely artifact" call(s) hidden.`)}</div>}
          </div>
        );
      })}
      <LinkBar links={g.links} />
    </div>
  );
}
