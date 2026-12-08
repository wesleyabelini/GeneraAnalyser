import { Activity, Map as MapIcon } from "lucide-react";
import { useState } from "react";
import { ChromosomeZoom, Ideogram } from "../components/Ideogram";
import { Term } from "../components/Term";
import { VariantTable } from "../components/VariantTable";
import { Callout, SectionTitle, Spinner, Stat } from "../components/ui";
import { api, type Sample } from "../lib/api";
import { fmtMb, fmtPos, pct, SAMPLE_COLOR, SAMPLE_LABEL } from "../lib/format";
import { t } from "../lib/i18n";
import { useStore } from "../lib/store";
import { useAsync } from "../lib/useAsync";

export function Overview() {
  const { shown: samples, family, showArtifacts } = useStore();
  const sum = useAsync(() => api.summary(), []);
  const ideo = useAsync(() => api.ideogram(showArtifacts), [showArtifacts]);
  const [chrom, setChrom] = useState<string | null>(null);
  const [region, setRegion] = useState<[number, number] | null>(null);

  const s = sum.data;
  const plp = (smp: Sample) => {
    const c = s?.carrier_counts?.[smp] ?? {};
    const pick = (k: string) => (c[k]?.confiavel ?? 0) + (c[k]?.confirmar ?? 0);
    return { plp: pick("pathogenic") + pick("likely_pathogenic"), conf: (c.pathogenic?.confirmar ?? 0) + (c.likely_pathogenic?.confirmar ?? 0), art: Object.values(c).reduce((a: number, x: any) => a + (x.artefato ?? 0), 0), drug: pick("drug_response"), risk: pick("risk_factor") };
  };

  return (
    <div className="space-y-5">
      {sum.loading ? <Spinner /> : s && (
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          {samples.map((smp) => {
            const info = s.samples.find((x: any) => x.id === smp);
            if (!info) return null;
            const k = plp(smp);
            return (
              <Stat key={smp} label={<>{SAMPLE_LABEL[smp]} · <Term k="microarranjo">{info.chip}</Term></>} accent={SAMPLE_COLOR[smp]}
                value={`${fmtPos(info.n_called)} SNPs`}
                sub={<><Term k="callrate">call rate</Term> {pct(info.call_rate)} · <Term k="clnsig">P/LP</Term> {t("portador", "carrier")}: <b className="text-slate-200">{k.plp}</b> ({k.conf} {t("a confirmar", "to confirm")}) · {k.art} <Term k="falsopositivo">{t("artefatos", "artifacts")}</Term> {t("filtrados", "filtered out")}</>} />
            );
          })}
          {Object.entries(s.inheritance_qc?.duos ?? {}).map(([p, d]: [string, any]) => (
            <Stat key={p} label={<Term k="erromendeliano">{t("QC Mendeliano", "Mendelian QC")} ({SAMPLE_LABEL[p as Sample]}→{SAMPLE_LABEL.filho})</Term>} accent="text-emerald-300"
              value={pct(d.mendelian_error_rate, 3)}
              sub={<>{fmtPos(d.autosomal_compared)} {t(" SNPs autossômicos", " autosomal SNPs")}
                {d.y_compared ? ` · ${t("Y idêntico", "Y identical")} ${d.y_match}/${d.y_compared}` : ""}
                {d.x_compared ? ` · X ${d.x_match}/${d.x_compared}` : ""}
                {d.mt_compared ? ` · MT ${d.mt_match}/${d.mt_compared}` : ""}</>} />
          ))}
          {s.inheritance_qc?.trio && (
            <Stat label={<Term k="trio">{t("QC do trio", "Trio QC")} ({SAMPLE_LABEL.pai} + {SAMPLE_LABEL.mae} → {SAMPLE_LABEL.filho})</Term>} accent="text-emerald-300"
              value={pct(s.inheritance_qc.trio.trio_error_rate, 3)}
              sub={<>{fmtPos(s.inheritance_qc.trio.trio_compared)} {t(" SNPs nos três · origem resolvida em ", " SNPs in all three · origin resolved for ")}{pct(s.inheritance_qc.trio.phased_rate)}{t(" dos heterozigotos do filho", " of the child's heterozygous sites")}</>} />
          )}
          <Stat label="APOE" accent="text-indigo-300"
            value={<span className="text-lg">{family.map((f) => `${SAMPLE_LABEL[f]} ${s.apoe?.[f]?.genotype ?? t("n/c", "n/a")}`).join(" · ")}</span>}
            sub={s.apoe?.transmission} />
        </div>
      )}

      <section className="card p-4">
        <SectionTitle icon={<MapIcon size={17} className="text-indigo-400" />} title={t("Ideograma — densidade de variantes clínicas com alelo presente", "Ideogram — density of clinical variants with the allele present")}>
          <Legend samples={samples} />
        </SectionTitle>
        {ideo.loading || !ideo.data ? <Spinner /> : (
          <Ideogram bands={ideo.data.bands} bins={ideo.data.bins} binSize={ideo.data.bin_size} selected={chrom}
            onSelect={(c) => { setChrom(c); setRegion(null); }} />
        )}
        <p className="mt-1 text-xs text-slate-500">
          {t(
            "Heat spots = variantes ClinVar relevantes (P/LP, risco, fármaco, associação, protetora) em que a pessoa carrega o alelo, por janela de 2 Mb. Borda branca = contém Patogênica/Prov. patogênica. Clique num cromossomo para ampliar.",
            "Heat spots = relevant ClinVar variants (P/LP, risk, drug, association, protective) where the person carries the allele, per 2 Mb window. White border = contains Pathogenic/Likely pathogenic. Click a chromosome to zoom in.",
          )}
        </p>
      </section>

      {chrom && ideo.data && (
        <ChromPanel chrom={chrom} region={region} setRegion={setRegion} ideo={ideo.data} />
      )}
      {sum.data && <Callout tone="warn">
        {t(
          "Microarranjos genotipam ~600 mil posições pré-definidas (~0,02% do genoma). Variantes raras chamadas por chip têm alta taxa de falso-positivo e precisam de confirmação clínica; a ausência de achados não exclui doença genética.",
          "Genotyping arrays test ~600 thousand predefined positions (~0.02% of the genome). Rare variants called by a chip have a high false-positive rate and need clinical confirmation; the absence of findings does not rule out genetic disease.",
        )}{" "}
        {t("ClinVar de", "ClinVar from")} {s?.meta?.clinvar_date}; {t("referência", "reference")} {s?.meta?.build}.
      </Callout>}
    </div>
  );
}

function Legend({ samples }: { samples: Sample[] }) {
  return (
    <div className="flex items-center gap-3 text-xs text-slate-400">
      {samples.length > 1 && <span><b>{t("esq.", "left")}</b> {samples.filter((x) => x !== "filho").map((x) => <b key={x} className={`mr-1 ${SAMPLE_COLOR[x]}`}>{SAMPLE_LABEL[x]}</b>)}
        · <b>{t("dir.", "right")}</b> <b className={SAMPLE_COLOR.filho}>{SAMPLE_LABEL.filho}</b></span>}
      <span className="flex items-center gap-1">{t("poucas", "few")}
        <span className="h-2.5 w-14 rounded" style={{ background: "linear-gradient(90deg,hsl(48 95% 60%),hsl(24 95% 54%),hsl(0 95% 48%))" }} /> {t("muitas", "many")}</span>
    </div>
  );
}

function ChromPanel({ chrom, region, setRegion, ideo }: { chrom: string; region: [number, number] | null; setRegion: (r: [number, number] | null) => void; ideo: any }) {
  const { showArtifacts, shown: samples } = useStore();
  const [start, end] = region ?? [1, 300_000_000];
  const reg = useAsync(() => api.region(chrom, start, end, showArtifacts), [chrom, start, end, showArtifacts]);
  const vs = (reg.data?.variants ?? []).filter((v) => samples.some((s) => ((v as any)[`${s}_dosage`] ?? 0) > 0) || v.eoad_gene);
  const genes = (reg.data?.genes ?? []).filter((g) => g.n_variants);
  return (
    <section className="card p-4">
      <SectionTitle icon={<Activity size={17} className="text-indigo-400" />}
        title={`${t("Cromossomo", "Chromosome")} ${chrom}${region ? ` · ${fmtMb(region[0])}–${fmtMb(region[1])}` : t(" · inteiro", " · whole")}`}>
        {region && <button className="btn-ghost" onClick={() => setRegion(null)}>{t("Ver cromossomo inteiro", "Show whole chromosome")}</button>}
      </SectionTitle>
      <ChromosomeZoom chrom={chrom} bands={ideo.bands} bins={ideo.bins[chrom] ?? []} binSize={ideo.bin_size} region={region} onRegion={setRegion} />
      <p className="mb-3 text-xs text-slate-500">{t("Clique numa janela para filtrar a região.", "Click a window to filter the region.")} {samples.length > 1 && `${t("Faixas acima do cromossomo", "Tracks above the chromosome")} = ${samples.filter((x) => x !== "filho").map((x) => SAMPLE_LABEL[x]).join(t(" e ", " and "))} · ${t("abaixo", "below")} = ${SAMPLE_LABEL.filho}.`}</p>
      {reg.loading ? <Spinner /> : (
        <>
          {genes.length > 0 && (
            <div className="mb-3 flex flex-wrap gap-1.5">
              {genes.slice(0, 80).map((g) => (
                <span key={g.symbol} className="chip bg-slate-800 text-slate-300 ring-slate-700" title={`${g.chrom}:${fmtPos(g.start)}-${fmtPos(g.end)}`}>
                  {g.symbol} <b className="text-amber-300">{g.n_variants}</b>
                </span>
              ))}
            </div>
          )}
          <div className="max-h-[60vh] overflow-y-auto rounded-lg border border-slate-800">
            <VariantTable items={vs} />
          </div>
        </>
      )}
    </section>
  );
}
