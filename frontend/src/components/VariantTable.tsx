import type { Variant } from "../lib/api";
import { fmtPos } from "../lib/format";
import { t } from "../lib/i18n";
import { useStore } from "../lib/store";
import { Term } from "./Term";
import { Genotype, SampleTag, SigBadge, Stars } from "./ui";

/** Tabela de variantes; clique abre o drawer de detalhes. */
export function VariantTable({ items, showInheritance = true, empty }: { items: Variant[]; showInheritance?: boolean; empty?: string }) {
  const { profile, shown, openVariant } = useStore();
  const samples = shown;
  if (!items.length) return <div className="p-6 text-center text-sm text-slate-500">{empty ?? t("Nenhuma variante com os filtros atuais.", "No variants match the current filters.")}</div>;
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead className="border-b border-slate-800 bg-slate-900/80">
          <tr>
            <th className="th">Gene / <Term k="rsid">rsID</Term></th>
            <th className="th"><Term k="grch37">{t("Posição", "Position")}</Term></th>
            <th className="th"><Term k="clinvar">ClinVar</Term></th>
            <th className="th min-w-[220px]">{t("Condição", "Condition")}</th>
            {samples.map((s) => <th key={s} className="th"><SampleTag s={s} /></th>)}
            {showInheritance && profile === "compare" && <th className="th"><Term k="mendel">{t("Herança no filho", "Inheritance in the child")}</Term></th>}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-800/70">
          {items.map((v) => (
            <tr key={v.id} onClick={() => openVariant(v.id)} className="cursor-pointer hover:bg-slate-800/40">
              <td className="td">
                <div className="font-semibold text-slate-100">{v.gene ?? "—"}</div>
                <div className="font-mono text-xs text-slate-400">{v.rsid ?? `VCV${v.clinvar_id}`}</div>
              </td>
              <td className="td whitespace-nowrap font-mono text-xs text-slate-400">
                chr{v.chrom}:{fmtPos(v.pos)}
                <div className="text-slate-500">{v.ref.slice(0, 6)}{v.ref.length > 6 && "…"}›{v.alt.slice(0, 6)}{v.alt.length > 6 && "…"}</div>
              </td>
              <td className="td">
                <SigBadge cls={v.sig_class} text={v.clnsig} />
                <div className="mt-1"><Stars n={v.stars} /></div>
              </td>
              <td className="td text-xs text-slate-300">
                <div className="line-clamp-2">{v.conditions || "—"}</div>
                {v.consequence && <div className="mt-0.5 text-[11px] text-slate-500">{v.consequence.replaceAll("_", " ")}</div>}
              </td>
              {samples.map((s) => <td key={s} className="td"><Genotype v={v} s={s} /></td>)}
              {showInheritance && profile === "compare" && <td className="td text-xs text-slate-400">{v.inheritance}</td>}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
