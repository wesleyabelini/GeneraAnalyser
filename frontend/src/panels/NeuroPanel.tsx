import { Brain, EyeOff, ShieldCheck, Users } from "lucide-react";
import { useState } from "react";
import { HowComputedApoe } from "../components/HowComputed";
import { Term } from "../components/Term";
import { VariantTable } from "../components/VariantTable";
import { Callout, SampleTag, SectionTitle, Spinner } from "../components/ui";
import { api, type Sample } from "../lib/api";
import { fmtPos, SAMPLE_FILL, SAMPLE_LABEL } from "../lib/format";
import { useStore } from "../lib/store";
import { useAsync } from "../lib/useAsync";

const GENES = ["PSEN1", "APP", "PSEN2", "APOE"] as const;

export function NeuroPanel() {
  const { shown, family, openRsid } = useStore();
  const samples = shown;
  const { data, loading, error } = useAsync(() => api.eoad(), []);
  const [gene, setGene] = useState<(typeof GENES)[number]>("PSEN1");
  if (loading) return <Spinner />;
  if (error || !data) return <div className="text-red-300">{error}</div>;
  const g = data.genes[gene];
  const vs = data.variants.filter((v: any) => v.eoad_gene === gene && samples.some((s) => v[`${s}_gt`] != null));

  return (
    <div className="space-y-5">
      <Callout tone="warn">{data.disclaimer}</Callout>

      {/* APOE */}
      <section className="card p-4">
        <SectionTitle icon={<Brain size={17} className="text-indigo-400" />} title="APOE — haplótipo ε2/ε3/ε4 (rs429358 + rs7412)">
          <span className="text-xs text-slate-400"><Term k="apoe">o que é APOE?</Term> · <Term k="haplotipo">haplótipo</Term> · <Term k="eoad">EOAD</Term> · <Term k="penetrancia">penetrância</Term></span>
        </SectionTitle>
        <div className={`grid gap-3 ${family.length > 2 ? "md:grid-cols-3" : "md:grid-cols-2"}`}>
          {family.map((s) => {
            const a = data.apoe[s] ?? {};
            return (
              <div key={s} className="rounded-lg bg-slate-900 p-3">
                <SampleTag s={s} />
                <div className="mt-1 text-2xl font-semibold">{a.genotype ?? "não determinável"}</div>
                <div className="mt-1 font-mono text-xs text-slate-400">rs429358 = {a.rs429358 ?? "não coberto"} · rs7412 = {a.rs7412 ?? "não coberto"}</div>
                <div className="mt-1 text-xs text-slate-300">{a.status}</div>
              </div>
            );
          })}
        </div>
        <p className="mt-3 text-sm text-slate-300"><Users size={14} className="mr-1 inline text-slate-500" />{data.apoe.transmission}</p>
        <div className="mt-2 flex gap-2">
          <button className="btn-ghost" onClick={() => openRsid("rs429358")}>rs429358</button>
          <button className="btn-ghost" onClick={() => openRsid("rs7412")}>rs7412</button>
        </div>
        <div className="mt-3"><HowComputedApoe /></div>
      </section>

      {/* Compartilhada */}
      <section className="card p-4">
        <SectionTitle icon={<ShieldCheck size={17} className="text-emerald-400" />} title="Variante patogênica compartilhada na família (PSEN1 / APP / PSEN2 / APOE)" />
        {data.shared_pathogenic_het.length === 0 ? (
          <p className="text-sm text-emerald-300">Nenhuma variante patogênica / provavelmente patogênica / fator de risco foi detectada em mais de um membro da família, entre as posições cobertas pelos chips.</p>
        ) : (
          <ul className="space-y-1 text-sm">{data.shared_pathogenic_het.map((x: any) => <li key={x.id}>{x.gene} {x.rsid} — {x.sig} ({family.map((s) => `${SAMPLE_LABEL[s]} ${x.gt?.[s] ?? "—"}`).join(", ")}) [{Object.values(x.qc ?? {}).join(" / ")}]</li>)}</ul>
        )}
        <div className="mt-3 grid gap-2 md:grid-cols-4">
          {GENES.map((gn) => {
            const d = data.genes[gn];
            return (
              <div key={gn} className="rounded-lg bg-slate-900 p-3 text-xs">
                <div className="text-sm font-semibold">{gn}</div>
                {family.map((s) => (
                  <div key={s} className="mt-1 flex justify-between"><SampleTag s={s} />
                    <span>{d.carriers[s]?.length ? <b className="text-amber-300">{d.carriers[s].length} portador(a)</b> : <span className="text-slate-400">sem P/LP</span>}</span>
                  </div>
                ))}
              </div>
            );
          })}
        </div>
      </section>

      {/* Cobertura por gene */}
      <section className="card p-4">
        <SectionTitle icon={<EyeOff size={17} className="text-amber-400" />} title="Cobertura do chip e pontos cegos exônicos">
          <div className="flex rounded-lg border border-slate-700 p-0.5">
            {GENES.map((gn) => (
              <button key={gn} onClick={() => setGene(gn)} className={`rounded-md px-3 py-1 text-xs font-semibold ${gene === gn ? "bg-indigo-600 text-white" : "text-slate-400 hover:text-slate-200"}`}>{gn}</button>
            ))}
          </div>
        </SectionTitle>

        <div className="grid gap-3 text-sm md:grid-cols-4">
          <Info k="Região (GRCh37)" v={`chr${g.chrom}:${fmtPos(g.start)}–${fmtPos(g.end)}`} />
          <Info k="Transcrito canônico" v={`${g.transcript} · ${g.coding_exons} exons codificantes · ${fmtPos(g.coding_bp)} pb CDS`} />
          <Info k="Sondas no gene (a) — total / em CDS" v={samples.map((s) => `${SAMPLE_LABEL[s]} ${g.probes[s]?.length ?? 0} / ${g.probes_in_coding[s] ?? 0}`).join(" · ")} />
          <Info k="ClinVar P/LP conhecidas cobertas" v={samples.map((s) => `${SAMPLE_LABEL[s]} ${g.clinvar_plp_covered[s] ?? 0}/${g.clinvar_plp}`).join(" · ")} />
        </div>

        <ExonMap g={g} samples={samples} />

        <h3 className="mb-2 mt-4 text-xs font-semibold uppercase tracking-wider text-slate-500">(a) Sondas do chip neste gene</h3>
        <div className="max-h-[40vh] overflow-y-auto rounded-lg border border-slate-800"><VariantTable items={vs} empty="Nenhuma sonda com anotação ClinVar neste gene." /></div>
        <div className="mt-2 flex flex-wrap gap-1.5">
          {samples.flatMap((s) => (g.probes[s] ?? []).map((p: any) => (
            <button key={s + p.probe + p.pos} onClick={() => p.rsid && openRsid(p.rsid)}
              className={`chip ring-slate-700 ${p.coding ? "bg-indigo-500/15 text-indigo-200" : "bg-slate-800 text-slate-400"}`}
              title={`${s} · ${p.probe} · chr${g.chrom}:${p.pos}${p.exon ? ` · exon ${p.exon}` : " · intrônico"}`}>
              <span style={{ color: SAMPLE_FILL[s as Sample] }}>●</span>{p.rsid ?? p.probe} <span className="font-mono">{p.gt}</span>
            </button>
          )))}
        </div>

        <h3 className="mb-2 mt-4 text-xs font-semibold uppercase tracking-wider text-slate-500">
          (c) Pontos cegos — variantes P/LP do ClinVar em {gene} NÃO genotipadas ({g.uncovered_plp.length})
        </h3>
        <div className="max-h-[36vh] overflow-y-auto rounded-lg border border-slate-800">
          <table className="w-full text-xs">
            <thead className="sticky top-0 bg-slate-900"><tr><th className="th">Posição</th><th className="th">Exon</th><th className="th">HGVS</th><th className="th">Classe</th><th className="th">Consequência</th><th className="th">Ausente em</th></tr></thead>
            <tbody className="divide-y divide-slate-800/70">
              {g.uncovered_plp.map((u: any) => (
                <tr key={u.clinvar_id}>
                  <td className="td font-mono">{fmtPos(u.pos)}</td>
                  <td className="td">{u.exon ?? "intrônico"}</td>
                  <td className="td max-w-[280px] truncate font-mono text-slate-400" title={u.hgvs}>{u.rsid ?? ""} {u.hgvs}</td>
                  <td className="td">{u.sig}</td>
                  <td className="td text-slate-400">{u.consequence?.replaceAll("_", " ")}</td>
                  <td className="td">{u.missing_in.join(", ")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}

function Info({ k, v }: { k: string; v: string }) {
  return <div className="rounded-lg bg-slate-900 p-3"><div className="text-[11px] uppercase tracking-wider text-slate-500">{k}</div><div className="mt-1 text-slate-200">{v}</div></div>;
}

/** Mapa de exons: largura ∝ tamanho; cor = coberto/cego por amostra; ▲ = P/LP do ClinVar. */
function ExonMap({ g, samples }: { g: any; samples: Sample[] }) {
  const exons = g.exons.filter((e: any) => e.coding_bp > 0);
  const total = exons.reduce((a: number, e: any) => a + e.coding_bp, 0);
  return (
    <div className="mt-4">
      <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">Exons codificantes ({g.transcript}) — sondas e variantes P/LP conhecidas</h3>
      <div className="space-y-1.5">
        {samples.map((s) => (
          <div key={s} className="flex items-center gap-2">
            <span className="w-12"><SampleTag s={s} /></span>
            <div className="flex h-9 flex-1 gap-[2px]">
              {exons.map((e: any) => {
                const probes = e[`probes_${s}`];
                const cov = e[`clinvar_plp_covered_${s}`];
                return (
                  <div key={e.exon} style={{ flexGrow: Math.max(e.coding_bp, total / 60) }}
                    className={`relative flex flex-col items-center justify-center rounded text-[10px] ${probes ? "bg-emerald-600/40 text-emerald-100" : "bg-rose-900/40 text-rose-200"}`}
                    title={`Exon ${e.exon}: ${e.coding_bp} pb CDS · ${probes} sonda(s) · P/LP ClinVar ${cov}/${e.clinvar_plp} cobertas`}>
                    <span className="font-semibold">{e.exon}</span>
                    {e.clinvar_plp > 0 && <span className="text-[9px] opacity-80">{cov}/{e.clinvar_plp}</span>}
                  </div>
                );
              })}
            </div>
          </div>
        ))}
      </div>
      <p className="mt-1.5 text-[11px] text-slate-500">
        <span className="text-emerald-300">verde</span> = exon com ≥1 sonda · <span className="text-rose-300">vermelho</span> = ponto cego (nenhuma sonda) · x/y = variantes P/LP do ClinVar no exon cobertas pelo chip.
        Mesmo exons "verdes" têm cobertura de poucas bases: o chip testa posições, não sequências.
      </p>
    </div>
  );
}
