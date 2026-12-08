import { Apple, Brain, Dna, Eye, GitBranch, GraduationCap, LayoutGrid, ListChecks, Lock, MessageSquare, Pill, Search, ShieldAlert, ShieldCheck } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { VariantDrawer } from "./components/VariantDrawer";
import { api, type PanelMeta, type Profile } from "./lib/api";
import { PROFILE_BG, SAMPLE_LABEL } from "./lib/format";
import { t } from "./lib/i18n";
import { useStore } from "./lib/store";
import { useAsync } from "./lib/useAsync";
import { ChatPanel } from "./panels/ChatPanel";
import { ClinvarPanel } from "./panels/ClinvarPanel";
import { InheritancePanel } from "./panels/InheritancePanel";
import { LearnPanel } from "./panels/LearnPanel";
import { GenesTab } from "./panels/GenePanel";
import { MarkerPanel } from "./panels/MarkerPanel";
import { NeuroPanel } from "./panels/NeuroPanel";
import { Overview } from "./panels/Overview";
import { PgxPanel } from "./panels/PgxPanel";

type Tab = { id: string; label: string; icon: ReactNode; el: () => ReactNode };
const ICONS: Record<string, ReactNode> = {
  apple: <Apple size={15} />, eye: <Eye size={15} />, shield: <ShieldCheck size={15} />,
};
const FIXED_HEAD: Tab[] = [
  { id: "overview", get label() { return t("Visão geral", "Overview"); }, icon: <LayoutGrid size={15} />, el: () => <Overview /> },
  { id: "neuro", get label() { return t("Neurologia & EOAD", "Neurology & EOAD"); }, icon: <Brain size={15} />, el: () => <NeuroPanel /> },
  { id: "pgx", get label() { return t("Farmacogenômica", "Pharmacogenomics"); }, icon: <Pill size={15} />, el: () => <PgxPanel /> },
];
const FIXED_TAIL: Tab[] = [
  { id: "clinvar", get label() { return t("ClinVar / Raras", "ClinVar / Rare"); }, icon: <ShieldAlert size={15} />, el: () => <ClinvarPanel /> },
  { id: "heranca", get label() { return t("Herança", "Inheritance"); }, icon: <GitBranch size={15} />, el: () => <InheritancePanel /> },
  { id: "chat", get label() { return t("Chat LLM", "LLM chat"); }, icon: <MessageSquare size={15} />, el: () => <ChatPanel /> },
  { id: "aprender", get label() { return t("Aprender", "Learn"); }, icon: <GraduationCap size={15} />, el: () => <LearnPanel /> },
];

/** Abas dos painéis YAML (panels/*.yaml): uma por 'tab'; painéis de genes com a mesma aba são agrupados. */
function panelTabs(panels: PanelMeta[]): Tab[] {
  const byTab = new Map<string, PanelMeta[]>();
  for (const p of panels) byTab.set(p.tab, [...(byTab.get(p.tab) ?? []), p]);
  return [...byTab.entries()].map(([tab, ps]) => ({
    id: tab, label: ps[0].tab_label, icon: ICONS[ps[0].icon ?? ""] ?? <ListChecks size={15} />,
    el: () => (ps[0].kind === "genes" ? <GenesTab panels={ps.filter((p) => p.kind === "genes")} /> : <MarkerPanel id={ps[0].id} />),
  }));
}

export default function App() {
  const [tab, setTab] = useState(() => location.hash.slice(1) || "overview");
  useEffect(() => { location.hash = tab; }, [tab]);
  const panels = useAsync(() => api.panels(), []);
  const TABS = [...FIXED_HEAD, ...panelTabs(panels.data ?? []), ...FIXED_TAIL];
  const current = TABS.find((t) => t.id === tab) ?? TABS[0];
  return (
    <div className="min-h-full">
      <Header />
      <nav className="sticky top-[57px] z-20 border-b border-slate-800 bg-slate-950/90 backdrop-blur">
        <div className="mx-auto flex max-w-[1600px] gap-1 overflow-x-auto px-4">
          {TABS.map((t) => (
            <button key={t.id} onClick={() => setTab(t.id)}
              className={`flex items-center gap-1.5 whitespace-nowrap border-b-2 px-3 py-2.5 text-sm font-medium ${tab === t.id ? "border-indigo-500 text-slate-100" : "border-transparent text-slate-400 hover:text-slate-200"}`}>
              {t.icon} {t.label}
            </button>
          ))}
        </div>
      </nav>
      <main className="mx-auto max-w-[1600px] p-4">{current.el()}</main>
      <VariantDrawer />
    </div>
  );
}

function Header() {
  const { family, profile, setProfile, showArtifacts, setShowArtifacts, studyMode, setStudyMode, model, setModel, openRsid, lang, setLang } = useStore();
  const [q, setQ] = useState("");
  const [llm, setLlm] = useState<{ online: boolean; models: string[]; default: string | null } | null>(null);
  useEffect(() => {
    api.llmStatus().then((s) => { setLlm(s); if (!model) setModel(s.default); }).catch(() => setLlm({ online: false, models: [], default: null }));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  const profiles: { id: Profile; label: string }[] = [
    ...family.map((s) => ({ id: s as Profile, label: SAMPLE_LABEL[s] })), { id: "compare", label: family.length > 2 ? t("Família", "Family") : t("Comparativo", "Compare") },
  ];
  return (
    <header className="sticky top-0 z-30 border-b border-slate-800 bg-slate-950/95 backdrop-blur">
      <div className="mx-auto flex max-w-[1600px] flex-wrap items-center gap-3 px-4 py-2.5">
        <div className="flex items-center gap-2">
          <Dna size={22} className="text-indigo-400" />
          <span className="font-semibold tracking-tight">GeneraAnalyser</span>
          <span className="hidden items-center gap-1 rounded-full bg-emerald-500/10 px-2 py-0.5 text-[11px] text-emerald-300 ring-1 ring-emerald-500/30 sm:flex"><Lock size={11} /> 100% local</span>
        </div>
        <div className="flex rounded-lg border border-slate-700 p-0.5">
          {profiles.map((p) => (
            <button key={p.id} onClick={() => setProfile(p.id)}
              className={`rounded-md px-3 py-1 text-xs font-semibold ${profile === p.id ? `${PROFILE_BG[p.id]} text-white` : "text-slate-400 hover:text-slate-200"}`}>
              {p.label}
            </button>
          ))}
        </div>
        <label className="flex items-center gap-1.5 text-xs text-slate-400" title={t("Mostrar chamadas classificadas como artefato provável pelo QC", "Show calls classified as likely artifacts by QC")}>
          <input type="checkbox" checked={showArtifacts} onChange={(e) => setShowArtifacts(e.target.checked)} /> {t("mostrar artefatos", "show artifacts")}
        </label>
        <button onClick={() => setStudyMode(!studyMode)} title={t("Modo estudo: termos sublinhados mostram a definição ao passar o mouse", "Study mode: underlined terms show a definition on hover")}
          className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs font-medium ring-1 ${studyMode ? "bg-indigo-500/15 text-indigo-200 ring-indigo-500/40" : "text-slate-400 ring-slate-700 hover:text-slate-200"}`}>
          <GraduationCap size={14} /> {studyMode ? t("modo estudo ligado", "study mode on") : t("modo estudo desligado", "study mode off")}
        </button>
        <form className="relative ml-auto" onSubmit={(e) => { e.preventDefault(); const r = q.trim().toLowerCase(); if (/^rs\d+$/.test(r)) openRsid(r); }}>
          <Search size={14} className="absolute left-2.5 top-2.5 text-slate-500" />
          <input className="input w-48 pl-8" placeholder={t("buscar rsID (ex. rs1801133)", "search rsID (e.g. rs1801133)")} value={q} onChange={(e) => setQ(e.target.value)} />
        </form>
        <div className="flex rounded-lg border border-slate-700 p-0.5" role="group" aria-label={t("Idioma", "Language")}>
          {(["pt", "en"] as const).map((l) => (
            <button key={l} onClick={() => setLang(l)} aria-pressed={lang === l}
              className={`rounded-md px-2 py-1 text-xs font-semibold ${lang === l ? "bg-slate-700 text-white" : "text-slate-400 hover:text-slate-200"}`}>
              {l.toUpperCase()}
            </button>
          ))}
        </div>
        <div className="flex items-center gap-1.5 text-xs">
          <span className={`h-2 w-2 rounded-full ${llm?.online ? "bg-emerald-400" : "bg-rose-500"}`} title={llm?.online ? t("LLM local online", "Local LLM online") : t("LLM local offline", "Local LLM offline")} />
          {llm?.online ? (
            <select className="input py-1 text-xs" value={model ?? ""} onChange={(e) => setModel(e.target.value)}>
              {llm.models.map((m) => <option key={m}>{m}</option>)}
            </select>
          ) : <span className="text-slate-500">LLM offline</span>}
        </div>
      </div>
    </header>
  );
}
