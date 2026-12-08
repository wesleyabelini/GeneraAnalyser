import { GitBranch, Users } from "lucide-react";
import { useState } from "react";
import { Term } from "../components/Term";
import { VariantTable } from "../components/VariantTable";
import { Callout, SampleTag, SectionTitle, Spinner, Stat } from "../components/ui";
import { api, type Sample } from "../lib/api";
import { fmtPos, pct, SAMPLE_LABEL } from "../lib/format";
import { useStore } from "../lib/store";
import { useAsync } from "../lib/useAsync";

// pai = cyan, mãe = lime (cores das pessoas); ambos = indigo; ambíguo/indeterminado = cinza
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
  const items = origin ? data.items.filter((v: any) => v.inheritance === origin) : data.items;

  return (
    <div className="space-y-4">
      {duos.map(([p, qc]) => (
        <section key={p} className="space-y-2">
          <h3 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
            <SampleTag s={p} /> → <SampleTag s="filho" /> <span>· comparação da dupla</span>
          </h3>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Stat label={<><Term k="snp">SNPs</Term> <Term k="autossomo">autossômicos</Term> comparados</>} value={fmtPos(qc.autosomal_compared)} sub={`${fmtPos(qc.shared_positions)} posições comuns aos dois chips`} />
            <Stat label={<Term k="erromendeliano">Inconsistência mendeliana</Term>} value={pct(qc.mendelian_error_rate, 3)} accent="text-emerald-300" sub={`${fmtPos(qc.opposite_homozygous)} homozigotos opostos`} />
            <Stat label={<Term k="ibs">IBS2 / IBS1</Term>} value={`${pct(qc.ibs2 / (qc.autosomal_compared || 1))} / ${pct(qc.ibs1 / (qc.autosomal_compared || 1))}`} sub={`${SAMPLE_LABEL[p].toLowerCase()} e filho compartilham ≥1 alelo em todo locus`} />
            {p === "pai" ? (
              <Stat label="Cromossomo Y" value={`${qc.y_match}/${qc.y_compared}`} accent="text-cyan-300" sub="SNPs de Y idênticos (linhagem paterna)" />
            ) : (
              <Stat label="X e mitocôndria" value={`${qc.x_match}/${qc.x_compared}`} accent="text-lime-300"
                sub={`alelos do X do filho presentes na mãe · MT idêntico ${qc.mt_match}/${qc.mt_compared} (linhagem materna)`} />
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
            <Stat label="SNPs genotipados nos três" value={fmtPos(trio.trio_compared)} sub="autossomos, posições comuns aos três chips" />
            <Stat label={<Term k="erromendeliano">Erro mendeliano do trio</Term>} value={pct(trio.trio_error_rate, 3)} accent="text-emerald-300"
              sub={`${fmtPos(trio.trio_errors)} locos sem combinação possível · ${fmtPos(trio.denovo_like)} com alelo ausente nos dois pais`} />
            <Stat label={<Term k="fase">Heterozigotos do filho com origem resolvida</Term>} value={pct(trio.phased_rate)} accent="text-indigo-300"
              sub={`${fmtPos(trio.phased)} de ${fmtPos(trio.filho_het)}: pelo menos um genitor homozigoto`} />
            <Stat label={<Term k="denovo">Candidatos de novo</Term>} value={fmtPos(trio.denovo_like)} accent="text-amber-300"
              sub="num microarranjo, quase sempre erro de genotipagem" />
          </div>
        </section>
      ) : null}

      <Callout>
        {data.qc.note}{" "}
        {trio
          ? "Com o trio, cada alelo do filho é atribuído ao pai ou à mãe sempre que pelo menos um deles é homozigoto. Só fica ambíguo quando os três são heterozigotos."
          : `Só ${duos.map(([p]) => SAMPLE_LABEL[p].toLowerCase()).join(" e ")} foi genotipado(a): a origem de um alelo só é resolvida por exclusão (filho heterozigoto e genitor homozigoto, ${fmtPos(duos[0]?.[1].phase_informative ?? 0)} posições). Ao incluir gen/mother.csv (ou gen/father.csv) e reprocessar, o app passa a analisar o trio.`}
      </Callout>

      <section className="card p-4">
        <SectionTitle icon={<GitBranch size={17} className="text-indigo-400" />} title="Origem do alelo variante no filho (variantes clínicas relevantes)" />
        <div className="mb-3 flex h-4 overflow-hidden rounded-full bg-slate-800">
          {data.by_origin.map((o: any) => (
            <div key={o.inheritance} className={ORIGIN_COLOR[o.inheritance] ?? "bg-slate-600"} style={{ width: `${(100 * o.n) / total}%` }} title={`${o.inheritance}: ${o.n}`} />
          ))}
        </div>
        <div className="mb-3 flex flex-wrap gap-1.5">
          <button onClick={() => setOrigin(null)} className={`chip ${!origin ? "bg-indigo-600 text-white ring-indigo-500" : "text-slate-400 ring-slate-700"}`}>todas ({total})</button>
          {data.by_origin.map((o: any) => (
            <button key={o.inheritance} onClick={() => setOrigin(o.inheritance)}
              className={`chip ${origin === o.inheritance ? "bg-indigo-600 text-white ring-indigo-500" : "text-slate-300 ring-slate-700"}`}>
              <span className={`h-2 w-2 rounded-full ${ORIGIN_COLOR[o.inheritance] ?? "bg-slate-600"}`} /> {o.inheritance} ({o.n})
            </button>
          ))}
        </div>
        <div className="max-h-[60vh] overflow-y-auto rounded-lg border border-slate-800"><VariantTable items={items} /></div>
      </section>
    </div>
  );
}
