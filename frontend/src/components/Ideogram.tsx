import { useMemo, useState } from "react";
import type { Band, Bin, Sample } from "../lib/api";
import { fmtMb, SAMPLE_LABEL } from "../lib/format";
import { t } from "../lib/i18n";
import { useStore } from "../lib/store";

export const CHROMS = [...Array.from({ length: 22 }, (_, i) => String(i + 1)), "X", "Y"];

const STAIN: Record<string, string> = {
  gneg: "#cbd5e1", gpos25: "#94a3b8", gpos50: "#64748b", gpos75: "#475569", gpos100: "#334155",
  acen: "#f87171", gvar: "#818cf8", stalk: "#94a3b8",
};

/** Escala térmica: 0 → transparente; poucos → âmbar; muitos/PLP → vermelho. */
export function heat(n: number, max: number) {
  if (!n) return "transparent";
  const f = Math.min(1, Math.log1p(n) / Math.log1p(Math.max(max, 2)));
  const h = 48 - 48 * f; // 48 (âmbar) → 0 (vermelho)
  return `hsl(${h} 95% ${60 - 12 * f}%)`;
}

export function chromLengths(bands: Band[]) {
  const len: Record<string, number> = {};
  for (const b of bands) len[b.chrom] = Math.max(len[b.chrom] ?? 0, b.end);
  return len;
}

/** Faixa de heat spots de cada pessoa: genitores à esquerda do cromossomo, filho à direita. */
function lane(s: Sample, samples: Sample[], x: number, barW: number) {
  if (samples.length === 1 || s === "filho") return { x: x + barW + 2, w: 7 };
  const parents = samples.filter((p) => p !== "filho");
  if (parents.length === 1) return { x: x - 9, w: 7 };
  return parents.indexOf(s) === 0 ? { x: x - 15, w: 6 } : { x: x - 8, w: 6 };
}

interface Props {
  bands: Band[];
  bins: Record<string, Bin[]>;
  binSize: number;
  onSelect: (chrom: string) => void;
  selected?: string | null;
}

/** Ideograma dos 24 cromossomos com heat spots de variantes clínicas por bin. */
export function Ideogram({ bands, bins, binSize, onSelect, selected }: Props) {
  const { shown: samples } = useStore();
  const [hover, setHover] = useState<{ chrom: string; bin?: Bin; x: number; y: number } | null>(null);
  const len = useMemo(() => chromLengths(bands), [bands]);
  const byChrom = useMemo(() => {
    const m: Record<string, Band[]> = {};
    for (const b of bands) (m[b.chrom] ??= []).push(b);
    return m;
  }, [bands]);
  const max = useMemo(() => {
    let mx = 1;
    for (const c of Object.values(bins)) for (const b of c) for (const s of samples) mx = Math.max(mx, (b as any)[s] ?? 0);
    return mx;
  }, [bins, samples]);

  const W = 1200, H = 430, top = 28, colW = W / CHROMS.length, barW = 13;
  const maxLen = len["1"] ?? 249_250_621;
  const scale = (H - top - 20) / maxLen;

  return (
    <div className="relative">
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full select-none" role="img" aria-label={t("Ideograma cromossômico", "Chromosome ideogram")}>
        {CHROMS.map((c, i) => {
          const cx = i * colW + colW / 2;
          const h = (len[c] ?? 0) * scale;
          const x = cx - barW / 2;
          const totals = samples.map((s) => (bins[c] ?? []).reduce((a, b) => a + ((b as any)[s] ?? 0), 0));
          return (
            <g key={c} className="cursor-pointer" onClick={() => onSelect(c)}>
              <rect x={i * colW + 2} y={4} width={colW - 4} height={H - 8} rx={8}
                fill={selected === c ? "rgba(99,102,241,0.12)" : "transparent"} className="hover:fill-slate-800/40" />
              <text x={cx} y={18} textAnchor="middle" className="fill-slate-300 text-[12px] font-semibold">{c}</text>
              <clipPath id={`clip-${c}`}><rect x={x} y={top} width={barW} height={h} rx={barW / 2} /></clipPath>
              <g clipPath={`url(#clip-${c})`}>
                {(byChrom[c] ?? []).map((b, j) => (
                  <rect key={j} x={b.stain === "acen" ? x + 3 : x} width={b.stain === "acen" ? barW - 6 : barW}
                    y={top + b.start * scale} height={Math.max(0.6, (b.end - b.start) * scale)} fill={STAIN[b.stain] ?? "#64748b"} />
                ))}
              </g>
              <rect x={x} y={top} width={barW} height={h} rx={barW / 2} fill="none" stroke="#475569" strokeWidth={0.8} />
              {samples.map((s, si) => {
                const ln = lane(s, samples, x, barW);
                void si;
                return (bins[c] ?? []).map((b, k) => {
                  const n = (b as any)[s] ?? 0;
                  if (!n) return null;
                  const plp = (b as any)[`${s}_plp`] ?? 0;
                  return (
                    <rect key={`${s}-${k}`} x={ln.x} y={top + b.start * scale} width={ln.w} height={Math.max(2.5, binSize * scale)} rx={1.5}
                      fill={heat(n, max)} stroke={plp ? "#fff" : "none"} strokeWidth={plp ? 0.8 : 0}
                      onMouseEnter={(e) => setHover({ chrom: c, bin: b, x: e.clientX, y: e.clientY })}
                      onMouseLeave={() => setHover(null)} />
                  );
                });
              })}
              <text x={cx} y={top + h + 13} textAnchor="middle" className="fill-slate-500 text-[9px]">
                {totals.join(" · ")}
              </text>
            </g>
          );
        })}
      </svg>
      {hover?.bin && (
        <div className="pointer-events-none fixed z-50 rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs shadow-xl"
          style={{ left: hover.x + 12, top: hover.y + 12 }}>
          <div className="font-semibold">chr{hover.chrom}: {fmtMb(hover.bin.start)}–{fmtMb(hover.bin.end)}</div>
          {samples.map((s: Sample) => (
            <div key={s} className="text-slate-300">{SAMPLE_LABEL[s]}: {(hover.bin as any)[s] ?? 0} {t("variantes relevantes", "relevant variants")}
              {(hover.bin as any)[`${s}_plp`] ? ` (${(hover.bin as any)[`${s}_plp`]} P/LP)` : ""}</div>
          ))}
          <div className="text-slate-500">{hover.bin.annotated ?? 0} {t("sondas com anotação ClinVar", "probes with ClinVar annotation")}</div>
        </div>
      )}
    </div>
  );
}

/** Cromossomo horizontal ampliado, com bins clicáveis para selecionar região. */
export function ChromosomeZoom({ chrom, bands, bins, binSize, region, onRegion }: {
  chrom: string; bands: Band[]; bins: Bin[]; binSize: number;
  region: [number, number] | null; onRegion: (r: [number, number] | null) => void;
}) {
  const { shown: samples } = useStore();
  const cb = bands.filter((b) => b.chrom === chrom);
  const L = Math.max(...cb.map((b) => b.end));
  const W = 1200, pad = 10, sx = (W - 2 * pad) / L;
  const max = Math.max(1, ...bins.flatMap((b) => samples.map((s) => (b as any)[s] ?? 0)));
  // genitores acima do cromossomo, filho abaixo
  const parents = samples.filter((p) => p !== "filho");
  const row = (s: Sample) => samples.length === 1 ? { y: 4, h: 14 } : s === "filho" ? { y: 66, h: 14 }
    : parents.length === 1 ? { y: 4, h: 14 } : { y: parents.indexOf(s) === 0 ? 2 : 15, h: 11 };
  return (
    <svg viewBox={`0 0 ${W} 110`} className="w-full select-none">
      {bins.map((b, k) => {
        const sel = region && region[0] === b.start;
        return (
          <g key={k} className="cursor-pointer" onClick={() => onRegion(sel ? null : [b.start, b.end])}>
            <rect x={pad + (b.start - 1) * sx} y={0} width={binSize * sx} height={110} fill={sel ? "rgba(99,102,241,0.25)" : "transparent"} className="hover:fill-slate-700/30" />
            {samples.map((s) => {
              const n = (b as any)[s] ?? 0;
              const r = row(s);
              return n ? <rect key={s} x={pad + (b.start - 1) * sx + 0.5} y={r.y} width={Math.max(1, binSize * sx - 1)} height={r.h} rx={2} fill={heat(n, max)} /> : null;
            })}
          </g>
        );
      })}
      <clipPath id="zclip"><rect x={pad} y={28} width={L * sx} height={28} rx={14} /></clipPath>
      <g clipPath="url(#zclip)" pointerEvents="none">
        {cb.map((b, j) => <rect key={j} x={pad + b.start * sx} y={b.stain === "acen" ? 33 : 28} width={(b.end - b.start) * sx} height={b.stain === "acen" ? 18 : 28} fill={STAIN[b.stain]} />)}
      </g>
      <rect x={pad} y={28} width={L * sx} height={28} rx={14} fill="none" stroke="#475569" pointerEvents="none" />
      {cb.filter((_, j) => j % 3 === 0).map((b, j) => (
        <text key={j} x={pad + b.start * sx} y={98} className="fill-slate-500 text-[9px]" pointerEvents="none">{b.name}</text>
      ))}
    </svg>
  );
}
