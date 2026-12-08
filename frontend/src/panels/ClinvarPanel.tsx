import { AlertTriangle, ChevronLeft, ChevronRight, Search } from "lucide-react";
import { useState } from "react";
import { VariantTable } from "../components/VariantTable";
import { Callout, SectionTitle, Spinner } from "../components/ui";
import { api } from "../lib/api";
import { CLASS_META } from "../lib/format";
import { useStore } from "../lib/store";
import { t } from "../lib/i18n";
import { useAsync } from "../lib/useAsync";

const CLASSES = ["pathogenic", "likely_pathogenic", "conflicting_pathogenic", "risk_factor", "drug_response", "protective", "association"];
const PAGE = 100;

export function ClinvarPanel() {
  const { profile, showArtifacts } = useStore();
  const [classes, setClasses] = useState(["pathogenic", "likely_pathogenic", "conflicting_pathogenic", "risk_factor"]);
  const [q, setQ] = useState("");
  const [rareOnly, setRareOnly] = useState(false);
  const [minStars, setMinStars] = useState(0);
  const [page, setPage] = useState(0);
  const carrier = profile === "compare" ? "any" : profile;
  const { data, loading } = useAsync(
    () => api.variants({ classes: classes.join(","), q: q || undefined, carrier, include_artifacts: showArtifacts, rare: rareOnly || undefined, min_stars: minStars, limit: PAGE, offset: page * PAGE }),
    [classes.join(","), q, carrier, showArtifacts, rareOnly, minStars, page],
  );
  const reset = () => setPage(0);

  return (
    <div className="space-y-4">
      <Callout tone="warn">
        <AlertTriangle size={13} className="mr-1 inline" />
        {t("Variantes raras chamadas por microarranjo são frequentemente falsos-positivos (Weedon et al., BMJ 2021). Os achados marcados",
          "Rare variants called by a genotyping array are often false positives (Weedon et al., BMJ 2021). Findings marked")}
        <b> {t('"confirmar"', '"confirm"')}</b> {t("só devem ser considerados reais após sequenciamento clínico. Chamadas", "should only be considered real after clinical sequencing. Calls marked")} <b>{t('"artefato"', '"artifact"')}</b>{" "}
        {t("(homozigotos raros, indels com codificação I/D inconsistente, heterozigose em X de indivíduo XY, inconsistência mendeliana) ficam ocultas por padrão.",
          "(rare homozygotes, indels with inconsistent I/D coding, heterozygous X in an XY individual, Mendelian inconsistency) are hidden by default.")}
      </Callout>
      <section className="card p-4">
        <SectionTitle title={`${t("Variantes ClinVar com alelo presente", "ClinVar variants with the allele present")} — ${data?.total ?? "…"}`}>
          <div className="relative">
            <Search size={14} className="absolute left-2.5 top-2.5 text-slate-500" />
            <input className="input pl-8" placeholder={t("gene, condição, rsID…", "gene, condition, rsID…")} value={q} onChange={(e) => { setQ(e.target.value); reset(); }} />
          </div>
          <label className="flex items-center gap-1.5 text-xs text-slate-400"><input type="checkbox" checked={rareOnly} onChange={(e) => { setRareOnly(e.target.checked); reset(); }} /> {t("só raras", "rare only")}</label>
          <select className="input" value={minStars} onChange={(e) => { setMinStars(+e.target.value); reset(); }}>
            {[0, 1, 2, 3].map((n) => <option key={n} value={n}>≥ {n} {t("estrela(s)", "star(s)")}</option>)}
          </select>
        </SectionTitle>
        <div className="mb-3 flex flex-wrap gap-1.5">
          {CLASSES.map((c) => (
            <button key={c} onClick={() => { setClasses((x) => (x.includes(c) ? x.filter((y) => y !== c) : [...x, c])); reset(); }}
              className={`chip ${classes.includes(c) ? CLASS_META[c].cls : "bg-transparent text-slate-500 ring-slate-700"}`}>
              <span className={`h-1.5 w-1.5 rounded-full ${CLASS_META[c].dot}`} /> {CLASS_META[c].label}
            </button>
          ))}
        </div>
        {loading ? <Spinner /> : <div className="rounded-lg border border-slate-800"><VariantTable items={data?.items ?? []} /></div>}
        {data && data.total > PAGE && (
          <div className="mt-3 flex items-center justify-end gap-2 text-xs text-slate-400">
            <button className="btn-ghost" disabled={page === 0} onClick={() => setPage(page - 1)}><ChevronLeft size={14} /></button>
            {page * PAGE + 1}–{Math.min(data.total, (page + 1) * PAGE)} {t("de", "of")} {data.total}
            <button className="btn-ghost" disabled={(page + 1) * PAGE >= data.total} onClick={() => setPage(page + 1)}><ChevronRight size={14} /></button>
          </div>
        )}
      </section>
    </div>
  );
}
