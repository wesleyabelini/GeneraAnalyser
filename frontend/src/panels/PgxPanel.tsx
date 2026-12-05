import { Pill, Search } from "lucide-react";
import { useState } from "react";
import { Callout, LinkBar, SampleTag, SectionTitle, Spinner } from "../components/ui";
import { api, type PgxRow, type Sample } from "../lib/api";
import { sv } from "../lib/format";
import { useStore } from "../lib/store";
import { useAsync } from "../lib/useAsync";

const LEVELS = ["1A", "1B", "2A", "2B", "3"];
const CATS = ["Toxicity", "Dosage", "Efficacy", "Metabolism/PK", "Other"];
const CAT_PT: Record<string, string> = { Toxicity: "Toxicidade", Dosage: "Dose", Efficacy: "Eficácia", "Metabolism/PK": "Metabolismo/PK", Other: "Outra" };

export function PgxPanel() {
  const { profile, shown, openRsid } = useStore();
  const samples = shown;
  const [levels, setLevels] = useState(["1A", "1B", "2A"]);
  const [q, setQ] = useState("");
  const [cat, setCat] = useState<string | null>(null);
  const [onlyDiff, setOnlyDiff] = useState(false);
  const { data, loading } = useAsync(() => api.pgx(levels.join(","), q || undefined), [levels.join(","), q]);
  let items = (data?.items ?? []).filter((p) => samples.some((s) => sv(p, s, "gt")));
  if (cat) items = items.filter((p) => p.category.includes(cat));
  if (onlyDiff) items = items.filter((p) => new Set(samples.map((s) => sv(p, s, "gt"))).size > 1);

  return (
    <div className="space-y-4">
      <Callout>
        Anotações clínicas do PharmGKB/ClinPGx (CC BY-SA 4.0). Nível 1A/1B = diretrizes (CPIC/DPWG) ou evidência forte; 2A/2B = moderada; 3 = baixa.
        Genes com haplótipos-estrela (CYP2D6, CYP2C19, CYP2C9…) dependem de vários SNPs e de variação estrutural que o chip não mede —
        interprete cada SNP isoladamente com cautela e nunca altere medicação sem orientação médica.
      </Callout>
      <section className="card p-4">
        <SectionTitle icon={<Pill size={17} className="text-violet-400" />} title={`Farmacogenômica — ${items.length} anotações`}>
          <div className="relative">
            <Search size={14} className="absolute left-2.5 top-2.5 text-slate-500" />
            <input className="input pl-8" placeholder="fármaco, gene ou rsID" value={q} onChange={(e) => setQ(e.target.value)} />
          </div>
          <div className="flex rounded-lg border border-slate-700 p-0.5">
            {LEVELS.map((l) => (
              <button key={l} onClick={() => setLevels((x) => (x.includes(l) ? x.filter((y) => y !== l) : [...x, l]))}
                className={`rounded-md px-2 py-1 text-xs font-semibold ${levels.includes(l) ? "bg-violet-600 text-white" : "text-slate-400"}`}>{l}</button>
            ))}
          </div>
          <select className="input" value={cat ?? ""} onChange={(e) => setCat(e.target.value || null)}>
            <option value="">Todas categorias</option>
            {CATS.map((c) => <option key={c} value={c}>{CAT_PT[c]}</option>)}
          </select>
          {profile === "compare" && (
            <label className="flex items-center gap-1.5 text-xs text-slate-400"><input type="checkbox" checked={onlyDiff} onChange={(e) => setOnlyDiff(e.target.checked)} /> só genótipos diferentes</label>
          )}
        </SectionTitle>
        {loading ? <Spinner /> : (
          <div className="grid gap-3 xl:grid-cols-2">
            {items.slice(0, 300).map((p) => <PgxCard key={p.annotation_id} p={p} samples={samples} onRs={openRsid} />)}
          </div>
        )}
      </section>
    </div>
  );
}

function PgxCard({ p, samples, onRs }: { p: PgxRow; samples: Sample[]; onRs: (rs: string) => void }) {
  return (
    <div className="rounded-lg border border-slate-800 bg-slate-900/70 p-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className={`chip ${p.level.startsWith("1") ? "bg-violet-500/20 text-violet-200 ring-violet-500/40" : "bg-slate-700/40 text-slate-300 ring-slate-600"}`}>Nível {p.level}</span>
        <span className="font-semibold text-slate-100">{p.drugs}</span>
        <span className="text-xs text-slate-500">{p.category.split(";").map((c) => CAT_PT[c] ?? c).join(", ")}</span>
      </div>
      <div className="mt-1 text-xs text-slate-400">
        <button className="font-mono text-indigo-300 hover:underline" onClick={() => onRs(p.rsid)}>{p.rsid}</button> · {p.gene || "intergênico"} {p.phenotypes && `· ${p.phenotypes}`}
      </div>
      <div className="mt-2 space-y-1.5">
        {samples.map((s) => (
          <div key={s} className="text-xs">
            <SampleTag s={s} /> <span className="font-mono text-slate-200">{sv(p, s, "gt") ?? "não coberto"}</span>
            {sv(p, s, "note") && <span className="ml-1 text-amber-300">({sv(p, s, "note")})</span>}
            <p className="mt-0.5 text-slate-300">{sv(p, s, "text") ?? (sv(p, s, "gt") ? "Sem texto específico para este genótipo." : "")}</p>
          </div>
        ))}
      </div>
      <div className="mt-2"><LinkBar links={{ ...(p.links ?? {}), "Anotação": p.url }} /></div>
    </div>
  );
}
