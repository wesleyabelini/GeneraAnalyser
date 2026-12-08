import { GitBranch, Users } from "lucide-react";
import { useState } from "react";
import { Term } from "../components/Term";
import { VariantTable } from "../components/VariantTable";
import { Callout, SampleTag, SectionTitle, Spinner, Stat } from "../components/ui";
import { api, type Sample } from "../lib/api";
import { fmtPos, pct, SAMPLE_LABEL } from "../lib/format";
import { t } from "../lib/i18n";
import { useStore } from "../lib/store";
import { useAsync } from "../lib/useAsync";

// pai = cyan, mãe = lime (cores das pessoas); ambos = indigo; ambíguo/indeterminado = cinza.
// Chaves = `inheritance_key` (rótulo em português, estável); `inheritance` é o texto exibido (traduzido com lang=en).
const ORIGIN_COLOR: Record<string, string> = {
  paterna: "bg-cyan-500", "paterna (cromossomo Y)": "bg-cyan-400",
  materna: "bg-lime-500", "materna (X hemizigoto)": "bg-lime-400", "materna (mitocondrial)": "bg-lime-300",
  "ambos os pais": "bg-indigo-500",
  "ambígua (pai e filho heterozigotos)": "bg-slate-500", "ambígua (pai, mãe e filho heterozigotos)": "bg-slate-500",
  "pai portador, não transmitido": "bg-cyan-900", "mãe portadora, não transmitido": "bg-lime-900",
  "pai e mãe portadores, não transmitido": "bg-indigo-900",
};

export function InheritancePanel() {
  const { showArtifacts } = useStore();
  const { data, loading } = useAsync(() => api.inheritance(showArtifacts), [showArtifacts]);
  const [origin, setOrigin] = useState<string | null>(null);
  if (loading || !data) return <Spinner />;
  const duos: [Sample, any][] = Object.entries(data.qc.duos ?? {}) as [Sample, any][];
  const trio = data.qc.trio;
  const total = data.by_origin.reduce((a: number, x: any) => a + x.n, 0);
  const items = origin ? data.items.filter((v: any) => v.inheritance_key === origin) : data.items;

  return (
    <div className="space-y-4">
      {duos.map(([p, qc]) => (
        <section key={p} className="space-y-2">
          <h3 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
            <SampleTag s={p} /> → <SampleTag s="filho" /> <span>· {t("comparação da dupla", "duo comparison")}</span>
          </h3>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Stat label={<><Term k="snp">SNPs</Term> <Term k="autossomo">{t("autossômicos", "autosomal")}</Term> {t("comparados", "compared")}</>} value={fmtPos(qc.autosomal_compared)} sub={`${fmtPos(qc.shared_positions)} ${t("posições comuns aos dois chips", "positions shared by both chips")}`} />
            <Stat label={<Term k="erromendeliano">{t("Inconsistência mendeliana", "Mendelian inconsistency")}</Term>} value={pct(qc.mendelian_error_rate, 3)} accent="text-emerald-300" sub={`${fmtPos(qc.opposite_homozygous)} ${t("homozigotos opostos", "opposite homozygotes")}`} />
            <Stat label={<Term k="ibs">IBS2 / IBS1</Term>} value={`${pct(qc.ibs2 / (qc.autosomal_compared || 1))} / ${pct(qc.ibs1 / (qc.autosomal_compared || 1))}`} sub={t(`${SAMPLE_LABEL[p].toLowerCase()} e filho compartilham ≥1 alelo em todo locus`, `${SAMPLE_LABEL[p].toLowerCase()} and child share ≥1 allele at every locus`)} />
            {p === "pai" ? (
              <Stat label={t("Cromossomo Y", "Y chromosome")} value={`${qc.y_match}/${qc.y_compared}`} accent="text-cyan-300" sub={t("SNPs de Y idênticos (linhagem paterna)", "identical Y SNPs (paternal lineage)")} />
            ) : (
              <Stat label={t("X e mitocôndria", "X and mitochondria")} value={`${qc.x_match}/${qc.x_compared}`} accent="text-lime-300"
                sub={t(`alelos do X do filho presentes na mãe · MT idêntico ${qc.mt_match}/${qc.mt_compared} (linhagem materna)`, `child's X alleles present in the mother · MT identical ${qc.mt_match}/${qc.mt_compared} (maternal lineage)`)} />
            )}
          </div>
        </section>
      ))}

      {trio ? (
        <section className="space-y-2">
          <h3 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
            <Users size={14} /> <Term k="trio">Trio</Term> <SampleTag s="pai" /> + <SampleTag s="mae" /> → <SampleTag s="filho" />
          </h3>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Stat label={t("SNPs genotipados nos três", "SNPs genotyped in all three")} value={fmtPos(trio.trio_compared)} sub={t("autossomos, posições comuns aos três chips", "autosomes, positions shared by all three chips")} />
            <Stat label={<Term k="erromendeliano">{t("Erro mendeliano do trio", "Trio Mendelian error")}</Term>} value={pct(trio.trio_error_rate, 3)} accent="text-emerald-300"
              sub={t(`${fmtPos(trio.trio_errors)} locos sem combinação possível · ${fmtPos(trio.denovo_like)} com alelo ausente nos dois pais`, `${fmtPos(trio.trio_errors)} loci with no possible combination · ${fmtPos(trio.denovo_like)} with an allele absent in both parents`)} />
            <Stat label={<Term k="fase">{t("Heterozigotos do filho com origem resolvida", "Child's heterozygous sites with resolved origin")}</Term>} value={pct(trio.phased_rate)} accent="text-indigo-300"
              sub={t(`${fmtPos(trio.phased)} de ${fmtPos(trio.filho_het)}: pelo menos um genitor homozigoto`, `${fmtPos(trio.phased)} of ${fmtPos(trio.filho_het)}: at least one parent homozygous`)} />
            <Stat label={<Term k="denovo">{t("Candidatos de novo", "De novo candidates")}</Term>} value={fmtPos(trio.denovo_like)} accent="text-amber-300"
              sub={t("num microarranjo, quase sempre erro de genotipagem", "on a genotyping array, almost always a genotyping error")} />
          </div>
        </section>
      ) : null}

      <Callout>
        {data.qc.note}{" "}
        {trio
          ? t("Com o trio, cada alelo do filho é atribuído ao pai ou à mãe sempre que pelo menos um deles é homozigoto. Só fica ambíguo quando os três são heterozigotos.",
            "With the trio, each of the child's alleles is assigned to the father or the mother whenever at least one of them is homozygous. It only stays ambiguous when all three are heterozygous.")
          : t(`Só ${duos.map(([p]) => SAMPLE_LABEL[p].toLowerCase()).join(" e ")} foi genotipado(a): a origem de um alelo só é resolvida por exclusão (filho heterozigoto e genitor homozigoto, ${fmtPos(duos[0]?.[1].phase_informative ?? 0)} posições). Ao incluir gen/mother.csv (ou gen/father.csv) e reprocessar, o app passa a analisar o trio.`,
            `Only the ${duos.map(([p]) => SAMPLE_LABEL[p].toLowerCase()).join(" and ")} was genotyped: the origin of an allele is only resolved by exclusion (child heterozygous and parent homozygous, ${fmtPos(duos[0]?.[1].phase_informative ?? 0)} positions). Adding gen/mother.csv (or gen/father.csv) and reprocessing makes the app analyze the trio.`)}
      </Callout>

      <section className="card p-4">
        <SectionTitle icon={<GitBranch size={17} className="text-indigo-400" />} title={t("Origem do alelo variante no filho (variantes clínicas relevantes)", "Origin of the variant allele in the child (relevant clinical variants)")} />
        <div className="mb-3 flex h-4 overflow-hidden rounded-full bg-slate-800">
          {data.by_origin.map((o: any) => (
            <div key={o.inheritance_key} className={ORIGIN_COLOR[o.inheritance_key] ?? "bg-slate-600"} style={{ width: `${(100 * o.n) / total}%` }} title={`${o.inheritance}: ${o.n}`} />
          ))}
        </div>
        <div className="mb-3 flex flex-wrap gap-1.5">
          <button onClick={() => setOrigin(null)} className={`chip ${!origin ? "bg-indigo-600 text-white ring-indigo-500" : "text-slate-400 ring-slate-700"}`}>{t("todas", "all")} ({total})</button>
          {data.by_origin.map((o: any) => (
            <button key={o.inheritance_key} onClick={() => setOrigin(o.inheritance_key)}
              className={`chip ${origin === o.inheritance_key ? "bg-indigo-600 text-white ring-indigo-500" : "text-slate-300 ring-slate-700"}`}>
              <span className={`h-2 w-2 rounded-full ${ORIGIN_COLOR[o.inheritance_key] ?? "bg-slate-600"}`} /> {o.inheritance} ({o.n})
            </button>
          ))}
        </div>
        <div className="max-h-[60vh] overflow-y-auto rounded-lg border border-slate-800"><VariantTable items={items} /></div>
      </section>
    </div>
  );
}
