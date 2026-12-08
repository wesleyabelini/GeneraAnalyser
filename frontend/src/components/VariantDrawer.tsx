import { ArrowRightLeft, Dna, FlaskConical, Pill, X } from "lucide-react";
import { Fragment } from "react";
import { api, type PgxRow, type Sample, type Variant } from "../lib/api";
import { fmtPos, SAMPLE_LABEL, sv } from "../lib/format";
import { t } from "../lib/i18n";
import { useStore } from "../lib/store";
import { useAsync } from "../lib/useAsync";
import { HowComputedVariant } from "./HowComputed";
import { LlmExplain } from "./LlmStream";
import { Term } from "./Term";
import { Callout, Genotype, LinkBar, QcBadge, SampleTag, SigBadge, Spinner, Stars } from "./ui";

export function VariantDrawer() {
  const { drawer, closeDrawer } = useStore();
  if (!drawer) return null;
  return (
    <div className="fixed inset-0 z-40 flex justify-end" onClick={closeDrawer}>
      <div className="absolute inset-0 bg-black/50 backdrop-blur-[1px]" />
      <aside onClick={(e) => e.stopPropagation()}
        className="relative z-10 flex h-full w-full max-w-2xl flex-col overflow-y-auto border-l border-slate-800 bg-slate-950 shadow-2xl">
        <button onClick={closeDrawer} aria-label={t("Fechar", "Close")} title={t("Fechar", "Close")} className="absolute right-3 top-3 rounded-md p-1 text-slate-400 hover:bg-slate-800"><X size={18} /></button>
        {drawer.variantId ? <VariantDetail id={drawer.variantId} /> : <SnpDetail rsid={drawer.rsid!} />}
      </aside>
    </div>
  );
}

function VariantDetail({ id }: { id: number }) {
  const { data: v, loading, error } = useAsync(() => api.variant(id), [id]);
  if (loading) return <Spinner />;
  if (error || !v) return <div className="p-6 text-red-300">{error}</div>;
  return (
    <div className="space-y-4 p-5">
      <header className="pr-8">
        <div className="flex items-center gap-2 text-xs text-slate-500"><Dna size={14} /> chr{v.chrom}:{fmtPos(v.pos)} · GRCh37</div>
        <h2 className="mt-1 text-xl font-semibold text-slate-100">{v.gene ?? "—"} <span className="font-mono text-base text-slate-400">{v.rsid}</span></h2>
        <div className="mt-1 break-all font-mono text-xs text-slate-500">{v.hgvs && <><Term k="hgvs">HGVS</Term>: {v.hgvs}</>}</div>
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <SigBadge cls={v.sig_class} text={v.clnsig} />
          <span className="text-xs text-slate-300">{v.clnsig}</span>
          <Term k="estrelas"><Stars n={v.stars} /></Term>
          {v.eoad_gene && <span className="chip bg-indigo-500/15 text-indigo-300 ring-indigo-500/30">{t("Painel EOAD", "EOAD panel")}</span>}
          {v.rare ? <span className="chip bg-rose-500/10 text-rose-300 ring-rose-500/30"><Term k="af">{t("rara (<1%)", "rare (<1%)")}</Term></span> : null}
        </div>
      </header>

      <GenotypeCompare v={v} />

      {v.qc_note && <Callout tone="warn"><b><Term k="qc">{t("QC da chamada", "Call QC")}</Term>:</b> {v.qc_note}</Callout>}

      <HowComputedVariant id={v.id} />

      <section className="card divide-y divide-slate-800 text-sm">
        <Row k={<><Term k="refalt">{t("Alelos", "Alleles")}</Term> (<Term k="fita">{t("fita +", "+ strand")}</Term>)</>}>{v.ref} › {v.alt} <span className="text-slate-500">({v.variant_type})</span></Row>
        <Row k={<Term k="clnsig">{t("Condições", "Conditions")}</Term>}>{v.conditions || "—"}</Row>
        <Row k={<Term k="consequencia">{t("Consequência", "Consequence")}</Term>}>{v.consequence?.replaceAll("_", " ") || "—"}</Row>
        <Row k={<Term k="estrelas">{t("Revisão ClinVar", "ClinVar review")}</Term>}>{v.review_status}</Row>
        {v.clnsigconf && <Row k={t("Submissões", "Submissions")}>{v.clnsigconf}</Row>}
        <Row k={<Term k="af">{t("Frequência pop.", "Pop. frequency")}</Term>}>{v.af_exac != null ? `ExAC ${(v.af_exac * 100).toFixed(3)}%` : ""} {v.af_tgp != null ? ` · 1000G ${(v.af_tgp * 100).toFixed(3)}%` : ""}{v.af_exac == null && v.af_tgp == null && "—"}</Row>
        <Row k={<Term k="clinvar">ClinVar</Term>}>VCV{String(v.clinvar_id).padStart(9, "0")}</Row>
      </section>

      {!!v.pgx?.length && <PgxMini rows={v.pgx} />}

      <section>
        <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">{t("Fontes de estudo", "Study sources")}</h3>
        <LinkBar links={v.links} />
      </section>

      <LlmExplain variantId={v.id} />
    </div>
  );
}

/** Genitores à esquerda, origem do alelo no meio, filho à direita. */
function GenotypeCompare({ v }: { v: Variant }) {
  const { family } = useStore();
  const parents = family.filter((s) => s !== "filho");
  const order: Sample[] = [...parents, "filho"];
  return (
    <section className="grid items-stretch gap-2" style={{ gridTemplateColumns: `${parents.map(() => "1fr").join(" ")} auto 1fr` }}>
      {order.map((s) => (
        <Fragment key={s}>
          {s === "filho" && (
            <div className="flex flex-col items-center justify-center px-1 text-center text-[11px] text-slate-400">
              <ArrowRightLeft size={16} className="mb-1 text-slate-500" />
              <span className="max-w-[110px]"><Term k="mendel">{v.inheritance}</Term></span>
            </div>
          )}
          <div className="card p-3">
            <SampleTag s={s} />
            <div className="mt-1"><Genotype v={v} s={s} /></div>
            {sv(v, s, "note") && <div className="mt-1 text-[11px] text-slate-500">{sv(v, s, "note")}</div>}
            {sv(v, s, "probe") && <div className="mt-1 font-mono text-[10px] text-slate-600"><Term k="sonda">{t("sonda", "probe")}</Term> {sv(v, s, "probe")}</div>}
          </div>
        </Fragment>
      ))}
    </section>
  );
}

function PgxMini({ rows }: { rows: PgxRow[] }) {
  const { family } = useStore();
  return (
    <section className="card p-3">
      <h3 className="mb-2 flex items-center gap-2 text-sm font-semibold"><Pill size={15} className="text-violet-400" /> PharmGKB</h3>
      <div className="space-y-2">
        {rows.slice(0, 6).map((p) => (
          <div key={p.annotation_id} className="rounded-lg bg-slate-900 p-2 text-xs">
            <div className="flex items-center gap-2"><span className="chip bg-violet-500/15 text-violet-300 ring-violet-500/30">{t("Nível", "Level")} {p.level}</span><b>{p.drugs}</b><span className="text-slate-500">{p.category}</span></div>
            {family.map((s) => sv(p, s, "text") && (
              <p key={s} className="mt-1 text-slate-300"><SampleTag s={s} /> <span className="font-mono">{sv(p, s, "gt")}</span>: {sv(p, s, "text")}</p>
            ))}
          </div>
        ))}
      </div>
    </section>
  );
}

function Row({ k, children }: { k: React.ReactNode; children: React.ReactNode }) {
  return (
    <div className="grid grid-cols-[130px_1fr] gap-3 px-3 py-2">
      <div className="text-xs text-slate-500">{k}</div>
      <div className="text-slate-300">{children}</div>
    </div>
  );
}

/** Consulta de rsID livre (pode não ter anotação clínica). */
function SnpDetail({ rsid }: { rsid: string }) {
  const { openVariant, family } = useStore();
  const { data, loading, error } = useAsync(() => api.snp(rsid), [rsid]);
  if (loading) return <Spinner />;
  if (error || !data) return <div className="p-6 text-sm text-red-300">{error?.includes("404") ? t(`${rsid} não está em nenhum dos chips.`, `${rsid} is not on any of the chips.`) : error}</div>;
  return (
    <div className="space-y-4 p-5">
      <header className="pr-8">
        <div className="flex items-center gap-2 text-xs text-slate-500"><FlaskConical size={14} /> {t("Consulta de SNP", "SNP lookup")}</div>
        <h2 className="mt-1 text-xl font-semibold">{data.gene ?? t("intergênico", "intergenic")} <span className="font-mono text-base text-slate-400">{data.rsid}</span></h2>
      </header>
      <section className="card divide-y divide-slate-800">
        {data.genotypes.map((g: any, i: number) => (
          <div key={i} className="flex items-center justify-between px-3 py-2 text-sm">
            <span className="w-16"><SampleTag s={g.sample} /></span>
            <span className="font-mono text-lg">{g.gt}</span>
            <span className="font-mono text-xs text-slate-500">chr{g.chrom}:{fmtPos(g.pos)} · {g.probe}</span>
          </div>
        ))}
        {family.filter((s) => !data.genotypes.some((g: any) => g.sample === s)).map((s) => (
          <div key={s} className="flex items-center justify-between px-3 py-2 text-sm text-slate-500">
            <span className="w-16"><SampleTag s={s} /></span> {t(`não coberto pelo chip de ${SAMPLE_LABEL[s]}`, `not covered by ${SAMPLE_LABEL[s]}'s chip`)}
          </div>
        ))}
      </section>
      {data.variants.length > 0 && (
        <section className="card divide-y divide-slate-800">
          {data.variants.map((v: Variant) => (
            <button key={v.id} onClick={() => openVariant(v.id)} className="flex w-full items-center gap-2 px-3 py-2 text-left text-sm hover:bg-slate-800/50">
              <SigBadge cls={v.sig_class} /> <span className="font-mono text-xs">{v.ref}›{v.alt}</span>
              <span className="line-clamp-1 flex-1 text-xs text-slate-400">{v.conditions}</span>
              <QcBadge qc={v.filho_qc ?? v.mae_qc ?? v.pai_qc} />
            </button>
          ))}
        </section>
      )}
      {data.pgx.length > 0 && <PgxMini rows={data.pgx} />}
      <LinkBar links={data.links} />
      <LlmExplain rsid={data.rsid} />
    </div>
  );
}
