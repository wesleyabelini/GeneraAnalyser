import {
  BookOpen, CheckCircle2, Circle, Database, ExternalLink, Eye, Lightbulb, NotebookPen, Play, Search, ShieldAlert, Table2, Terminal, XCircle,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Callout, SectionTitle, Spinner } from "../components/ui";
import { api, type CheckResult, type Exercise, type SchemaTable, type SqlResult } from "../lib/api";
import { fmtPos } from "../lib/format";
import { GLOSSARY, GLOSSARY_GROUPS } from "../lib/glossary";
import { t } from "../lib/i18n";
import { loadPref, savePref } from "../lib/store";
import { useAsync } from "../lib/useAsync";

type Sub = "sql" | "glossario" | "notebooks";

export function LearnPanel() {
  const [sub, setSub] = useState<Sub>(() => loadPref("learnSub", "sql"));
  const go = (s: Sub) => { setSub(s); savePref("learnSub", s); };
  const tabs: { id: Sub; label: string; icon: JSX.Element }[] = [
    { id: "sql", label: t("Console SQL & exercícios", "SQL console & exercises"), icon: <Terminal size={14} /> },
    { id: "glossario", label: t("Glossário", "Glossary"), icon: <BookOpen size={14} /> },
    { id: "notebooks", label: t("Notebooks Jupyter", "Jupyter notebooks"), icon: <NotebookPen size={14} /> },
  ];
  return (
    <div className="space-y-4">
      <Callout>
        <b>{t("Trilha de aprendizado.", "Learning path.")}</b>{" "}
        {t("Tudo aqui roda sobre os seus próprios dados, localmente. Ative o", "Everything here runs on your own data, locally. Turn on")}{" "}
        <b>{t("modo estudo", "study mode")}</b>{" "}
        {t("na barra superior para ver definições ao passar o mouse nos termos sublinhados, e abra qualquer variante para ver o bloco",
          "in the top bar to see definitions when hovering over underlined terms, and open any variant to see the")}
        <b> {t('"Como chegamos aqui"', '"How we got here"')}</b>{" "}
        {t("com o passo a passo e o código de cada cálculo.", "block with the step-by-step and the code of each calculation.")}
      </Callout>
      <div className="flex flex-wrap gap-1.5">
        {tabs.map((tb) => (
          <button key={tb.id} onClick={() => go(tb.id)}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium ${sub === tb.id ? "bg-indigo-600 text-white" : "text-slate-400 ring-1 ring-slate-700 hover:text-slate-200"}`}>
            {tb.icon} {tb.label}
          </button>
        ))}
      </div>
      {sub === "sql" && <SqlLab />}
      {sub === "glossario" && <Glossary />}
      {sub === "notebooks" && <Notebooks />}
    </div>
  );
}

// ===========================================================================
// Console SQL + exercícios
// ===========================================================================
// O nível do exercício é uma chave (não traduzida pelo servidor); só o rótulo muda.
const LEVEL_COLOR: Record<string, string> = {
  básico: "text-emerald-300", intermediário: "text-amber-300", avançado: "text-rose-300",
};
const LEVEL_LABEL: Record<string, string> = {
  get básico() { return t("básico", "basic"); }, get intermediário() { return t("intermediário", "intermediate"); },
  get avançado() { return t("avançado", "advanced"); },
};
const levelLabel = (lv: string) => LEVEL_LABEL[lv] ?? lv;
const defaultSql = () => t("-- Ctrl+Enter executa. Experimente:", "-- Ctrl+Enter runs it. Try:") + "\nSELECT sample, gt, COUNT(*) AS n\nFROM genotypes\nWHERE chrom = '21'\nGROUP BY sample, gt\nORDER BY sample, n DESC";

function SqlLab() {
  const ex = useAsync(() => api.exercises(), []);
  const schema = useAsync(() => api.schema(), []);
  const [done, setDone] = useState<string[]>(() => loadPref("exDone", []));
  const [drafts, setDrafts] = useState<Record<string, string>>(() => loadPref("exDrafts", {}));
  const [current, setCurrent] = useState<Exercise | null>(null);
  const key = current?.id ?? "_free";
  const sql = drafts[key] ?? (current ? `-- ${current.title}\n` : defaultSql());
  const setSql = (s: string) => { const d = { ...drafts, [key]: s }; setDrafts(d); savePref("exDrafts", d); };

  const [result, setResult] = useState<SqlResult | null>(null);
  const [check, setCheck] = useState<CheckResult | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [hint, setHint] = useState(false);
  const [sol, setSol] = useState<{ sql: string; explanation: string } | null>(null);

  useEffect(() => { setResult(null); setCheck(null); setErr(null); setHint(false); setSol(null); }, [key]);

  const run = async () => {
    setBusy(true); setErr(null); setCheck(null);
    try { setResult(await api.sql(sql)); } catch (e) { setErr(String((e as Error).message)); setResult(null); }
    setBusy(false);
  };
  const verify = async () => {
    if (!current) return;
    setBusy(true); setErr(null);
    try {
      const r = await api.check(current.id, sql);
      setCheck(r); setResult(r.result);
      if (r.correct && !done.includes(current.id)) { const d = [...done, current.id]; setDone(d); savePref("exDone", d); }
    } catch (e) { setErr(String((e as Error).message)); setCheck(null); }
    setBusy(false);
  };
  const showSolution = async () => { if (current) setSol(await api.solution(current.id)); };

  const levels = useMemo(() => [...new Set((ex.data ?? []).map((e) => e.level))], [ex.data]);

  return (
    <div className="grid gap-4 xl:grid-cols-[250px_1fr_290px]">
      {/* exercícios */}
      <aside className="card h-fit p-3">
        <div className="mb-2 flex items-center justify-between">
          <h3 className="text-sm font-semibold">{t("Exercícios", "Exercises")}</h3>
          <span className="text-xs text-slate-500">{done.length}/{ex.data?.length ?? "…"} {t("feitos", "done")}</span>
        </div>
        <button onClick={() => setCurrent(null)}
          className={`mb-2 flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-xs ${!current ? "bg-slate-800 text-slate-100" : "text-slate-400 hover:bg-slate-800/50"}`}>
          <Terminal size={13} /> {t("Console livre", "Free console")}
        </button>
        {ex.loading && <Spinner />}
        {levels.map((lv) => (
          <div key={lv} className="mb-2">
            <div className={`px-2 text-[10px] font-semibold uppercase tracking-wider ${LEVEL_COLOR[lv] ?? "text-slate-400"}`}>{levelLabel(lv)}</div>
            {(ex.data ?? []).filter((e) => e.level === lv).map((e) => (
              <button key={e.id} onClick={() => setCurrent(e)}
                className={`flex w-full items-start gap-2 rounded-md px-2 py-1.5 text-left text-xs ${current?.id === e.id ? "bg-slate-800 text-slate-100" : "text-slate-300 hover:bg-slate-800/50"}`}>
                {done.includes(e.id) ? <CheckCircle2 size={13} className="mt-px shrink-0 text-emerald-400" /> : <Circle size={13} className="mt-px shrink-0 text-slate-600" />}
                <span>{e.title}<span className="block text-[10px] text-slate-500">{e.topic}</span></span>
              </button>
            ))}
          </div>
        ))}
      </aside>

      {/* editor */}
      <section className="min-w-0 space-y-3">
        {current && (
          <div className="card p-4">
            <div className="flex items-center gap-2 text-[11px]">
              <span className={`font-semibold uppercase tracking-wider ${LEVEL_COLOR[current.level]}`}>{levelLabel(current.level)}</span>
              <span className="text-slate-500">· {current.topic} · {t("tabelas", "tables")}: {current.tables.join(", ")}</span>
            </div>
            <h3 className="mt-1 text-base font-semibold">{current.title}</h3>
            <p className="mt-1 text-sm text-slate-300">{current.question}</p>
            <div className="mt-2 flex flex-wrap gap-2">
              <button className="btn-ghost text-xs" onClick={() => setHint(!hint)}><Lightbulb size={13} /> {t("dica", "hint")}</button>
              <button className="btn-ghost text-xs" onClick={showSolution}><Eye size={13} /> {t("ver solução", "show solution")}</button>
            </div>
            {hint && <div className="mt-2 rounded-md bg-amber-500/5 px-3 py-2 text-xs text-amber-200 ring-1 ring-amber-500/20">{current.hint}</div>}
            {sol && (
              <div className="mt-2 space-y-2 rounded-md bg-slate-900 p-3 text-xs">
                <pre className="overflow-x-auto whitespace-pre-wrap font-mono text-slate-200">{sol.sql}</pre>
                <p className="text-slate-400">{sol.explanation}</p>
                <button className="btn-ghost text-xs" onClick={() => setSql(sol.sql)}>{t("copiar para o editor", "copy to the editor")}</button>
              </div>
            )}
          </div>
        )}
        <div className="card overflow-hidden">
          <textarea value={sql} onChange={(e) => setSql(e.target.value)} spellCheck={false}
            onKeyDown={(e) => { if ((e.ctrlKey || e.metaKey) && e.key === "Enter") { e.preventDefault(); run(); } }}
            className="h-48 w-full resize-y bg-slate-950 p-3 font-mono text-[13px] leading-relaxed text-slate-100 outline-none" />
          <div className="flex flex-wrap items-center gap-2 border-t border-slate-800 bg-slate-900/60 px-3 py-2">
            <button className="btn-primary" disabled={busy} onClick={run}><Play size={14} /> {t("Executar", "Run")} <span className="text-[10px] opacity-70">Ctrl+Enter</span></button>
            {current && <button className="btn-ghost ring-1 ring-emerald-500/40" disabled={busy} onClick={verify}><CheckCircle2 size={14} className="text-emerald-400" /> {t("Verificar resposta", "Check answer")}</button>}
            <span className="ml-auto text-[11px] text-slate-500">{t("somente leitura · até 1000 linhas · limite de 15 s", "read-only · up to 1000 rows · 15 s limit")}</span>
          </div>
        </div>
        {check && (
          <div className={`flex items-start gap-2 rounded-lg px-3 py-2 text-sm ring-1 ${check.correct ? "bg-emerald-500/10 text-emerald-200 ring-emerald-500/30" : "bg-rose-500/10 text-rose-200 ring-rose-500/30"}`}>
            {check.correct ? <CheckCircle2 size={16} className="mt-0.5" /> : <XCircle size={16} className="mt-0.5" />}
            <div>
              {check.message}
              {!check.correct && <div className="mt-0.5 text-xs opacity-80">{t("Esperado", "Expected")}: {check.expected_rows} {t("linha(s), colunas", "row(s), columns")} {check.expected_columns.join(", ")}.</div>}
            </div>
          </div>
        )}
        {err && <div className="rounded-lg bg-rose-500/10 px-3 py-2 font-mono text-xs text-rose-200 ring-1 ring-rose-500/30">{err}</div>}
        {busy && <Spinner label={t("Executando…", "Running…")} />}
        {result && !busy && <ResultTable r={result} />}
      </section>

      {/* schema */}
      <aside className="h-fit">
        <SchemaBrowser tables={schema.data} onPick={(name) => setSql(`SELECT *\nFROM ${name}\nLIMIT 20`)} />
      </aside>
    </div>
  );
}

function ResultTable({ r }: { r: SqlResult }) {
  return (
    <div className="card overflow-hidden">
      <div className="flex items-center gap-2 border-b border-slate-800 px-3 py-1.5 text-xs text-slate-400">
        <Table2 size={13} /> {fmtPos(r.rows.length)} {t("linha(s)", "row(s)")}{r.truncated && t(" (cortado em 1000)", " (truncated at 1000)")} · {r.ms} ms
      </div>
      <div className="max-h-[50vh] overflow-auto">
        <table className="w-full font-mono text-xs">
          <thead className="sticky top-0 bg-slate-900">
            <tr>{r.columns.map((c, i) => <th key={i} className="th normal-case">{c}</th>)}</tr>
          </thead>
          <tbody className="divide-y divide-slate-800/60">
            {r.rows.map((row, i) => (
              <tr key={i} className="hover:bg-slate-800/30">
                {row.map((v, j) => <td key={j} className="max-w-[420px] truncate px-3 py-1 text-slate-300" title={String(v ?? "")}>{v === null ? <span className="text-slate-600">NULL</span> : String(v)}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function SchemaBrowser({ tables, onPick }: { tables: SchemaTable[] | null; onPick: (t: string) => void }) {
  const [open, setOpen] = useState<string | null>("genotypes");
  if (!tables) return <Spinner />;
  return (
    <div className="card p-3">
      <h3 className="mb-2 flex items-center gap-2 text-sm font-semibold"><Database size={14} className="text-indigo-400" /> {t("Tabelas do genome.db", "genome.db tables")}</h3>
      <div className="space-y-1">
        {tables.map((tb) => (
          <div key={tb.name}>
            <button onClick={() => setOpen(open === tb.name ? null : tb.name)}
              className="flex w-full items-center justify-between rounded-md px-2 py-1 text-left text-xs hover:bg-slate-800/50">
              <span className="font-mono text-slate-200">{tb.name}</span>
              <span className="text-slate-500">{fmtPos(tb.rows)}</span>
            </button>
            {open === tb.name && (
              <div className="mb-2 ml-2 border-l border-slate-800 pl-2">
                {tb.comment && <p className="mb-1 text-[11px] text-slate-400">{tb.comment}</p>}
                {tb.columns.map((c) => (
                  <div key={c.name} className="py-0.5 text-[11px]" title={c.comment}>
                    <span className="font-mono text-slate-300">{c.name}</span> <span className="text-slate-600">{c.type}</span>
                    {c.comment && <div className="text-[10px] leading-tight text-slate-500">{c.comment}</div>}
                  </div>
                ))}
                <button className="mt-1 text-[11px] text-indigo-300 hover:text-indigo-200" onClick={() => onPick(tb.name)}>→ {t("ver 20 linhas", "show 20 rows")}</button>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}

// ===========================================================================
// Glossário
// ===========================================================================
function Glossary() {
  const [q, setQ] = useState("");
  const norm = (s: string) => s.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase();
  const items = Object.entries(GLOSSARY).filter(([, g]) => !q || norm(`${g.term} ${g.short} ${g.more ?? ""}`).includes(norm(q)));
  return (
    <section className="card p-4">
      <SectionTitle icon={<BookOpen size={17} className="text-indigo-400" />} title={`${t("Glossário", "Glossary")} — ${items.length} ${t("termos", "terms")}`}>
        <div className="relative">
          <Search size={14} className="absolute left-2.5 top-2.5 text-slate-500" />
          <input className="input pl-8" placeholder={t("buscar termo…", "search term…")} value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
      </SectionTitle>
      {GLOSSARY_GROUPS.map((grp) => {
        const g = items.filter(([, gl]) => gl.group === grp);
        if (!g.length) return null;
        return (
          <div key={grp} className="mb-4">
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">{grp}</h3>
            <div className="grid gap-2 md:grid-cols-2 xl:grid-cols-3">
              {g.map(([k, gl]) => (
                <div key={k} className="rounded-lg bg-slate-900 p-3 text-xs">
                  <div className="text-sm font-semibold text-slate-100">{gl.term}</div>
                  <p className="mt-1 leading-relaxed text-slate-300">{gl.short}</p>
                  {gl.more && <p className="mt-1 leading-relaxed text-slate-400">{gl.more}</p>}
                  <a href={gl.source.url} target="_blank" rel="noreferrer noopener" className="mt-2 inline-flex items-center gap-1 text-indigo-300 hover:text-indigo-200">
                    {gl.source.label} <ExternalLink size={11} />
                  </a>
                </div>
              ))}
            </div>
          </div>
        );
      })}
    </section>
  );
}

// ===========================================================================
// Notebooks
// ===========================================================================
function Notebooks() {
  const { data, loading } = useAsync(() => api.notebooks(), []);
  return (
    <div className="space-y-4">
      <section className="card p-4">
        <SectionTitle icon={<NotebookPen size={17} className="text-indigo-400" />} title={t("Notebooks Jupyter: refaça os painéis com código", "Jupyter notebooks: rebuild the panels with code")} />
        <p className="text-sm text-slate-300">
          {t("Cada notebook refaz uma parte do app com Python e pandas, lendo os mesmos arquivos", "Each notebook rebuilds a part of the app with Python and pandas, reading the same files")}{" "}
          (<code>gen/*.csv</code>, <code>data/genome.db</code> {t("e as referências em", "and the references in")} <code>data/refs/</code>).{" "}
          {t("É a ponte entre usar a interface e escrever a sua própria análise.", "It is the bridge between using the interface and writing your own analysis.")}
        </p>
        <div className="mt-3 rounded-lg bg-slate-950 p-3 font-mono text-xs text-slate-300 ring-1 ring-slate-800">
          <div className="text-slate-500"># {t("uma vez", "once")}</div>
          <div>py -m pip install -r notebooks\requirements.txt</div>
          <div className="mt-1 text-slate-500"># {t("abrir (na pasta do projeto)", "open (in the project folder)")}</div>
          <div>py -m jupyter lab notebooks</div>
        </div>
        <div className="mt-3"><Callout tone="warn"><ShieldAlert size={13} className="mr-1 inline" />
          {t("As saídas das células mostram os seus genótipos. Antes de compartilhar um notebook ou enviar para o GitHub, limpe as saídas:",
            "Cell outputs show your genotypes. Before sharing a notebook or pushing it to GitHub, clear the outputs:")}
          <code className="ml-1">py -m jupyter nbconvert --clear-output --inplace notebooks\*.ipynb</code>
        </Callout></div>
      </section>
      {loading ? <Spinner /> : (
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {(data ?? []).map((n) => (
            <div key={n.file} className="card p-4">
              <div className="font-mono text-[11px] text-slate-500">{n.file}</div>
              <h3 className="mt-1 text-sm font-semibold text-slate-100">{n.title}</h3>
              <p className="mt-1 text-xs leading-relaxed text-slate-400">{n.description}</p>
            </div>
          ))}
          {data?.length === 0 && <p className="text-sm text-slate-500">{t("Nenhum notebook em notebooks/.", "No notebook in notebooks/.")}</p>}
        </div>
      )}
    </div>
  );
}
