import { BookOpen, ExternalLink } from "lucide-react";
import { useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { GLOSSARY } from "../lib/glossary";
import { t } from "../lib/i18n";
import { useStore } from "../lib/store";

/**
 * Termo do glossário. No modo estudo, aparece sublinhado e mostra a definição ao passar o mouse
 * (ou ao focar com o teclado). Fora do modo estudo, renderiza só o texto.
 */
export function Term({ k, children }: { k: string; children?: ReactNode }) {
  const { studyMode } = useStore();
  const g = GLOSSARY[k];
  const ref = useRef<HTMLSpanElement>(null);
  const timer = useRef<number>();
  const [pos, setPos] = useState<{ x: number; y: number; above: boolean } | null>(null);
  const label = children ?? g?.term ?? k;
  if (!studyMode || !g) return <>{label}</>;

  const open = () => {
    window.clearTimeout(timer.current);
    const r = ref.current?.getBoundingClientRect();
    if (!r) return;
    const above = r.bottom + 220 > window.innerHeight;
    setPos({ x: Math.min(Math.max(8, r.left), window.innerWidth - 328), y: above ? r.top - 6 : r.bottom + 6, above });
  };
  const close = () => { timer.current = window.setTimeout(() => setPos(null), 150); };

  return (
    <>
      <span ref={ref} tabIndex={0} onMouseEnter={open} onMouseLeave={close} onFocus={open} onBlur={close}
        className="cursor-help underline decoration-indigo-400/60 decoration-dotted underline-offset-[3px] outline-none focus-visible:ring-1 focus-visible:ring-indigo-400">
        {label}
      </span>
      {pos && createPortal(
        <div onMouseEnter={open} onMouseLeave={close} role="tooltip"
          style={{ left: pos.x, top: pos.y, transform: pos.above ? "translateY(-100%)" : undefined }}
          className="fixed z-[60] w-80 rounded-lg border border-indigo-500/40 bg-slate-900 p-3 text-left text-xs font-normal normal-case tracking-normal text-slate-300 shadow-2xl">
          <div className="mb-1 flex items-center gap-1.5 text-sm font-semibold text-indigo-300"><BookOpen size={13} /> {g.term}</div>
          <p className="leading-relaxed">{g.short}</p>
          {g.more && <p className="mt-1.5 leading-relaxed text-slate-400">{g.more}</p>}
          <a href={g.source.url} target="_blank" rel="noreferrer noopener"
            className="mt-2 inline-flex items-center gap-1 text-indigo-300 hover:text-indigo-200">
            {t("Fonte", "Source")}: {g.source.label} <ExternalLink size={11} />
          </a>
        </div>,
        document.body,
      )}
    </>
  );
}
