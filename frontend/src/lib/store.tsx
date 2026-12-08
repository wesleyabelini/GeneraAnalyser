import { createContext, Fragment, useContext, useEffect, useState, type ReactNode } from "react";
import { api, FAMILY, type Profile, type Sample } from "./api";
import { samplesFor } from "./format";
import { getLang, setLangGlobal, type Lang } from "./i18n";

/** Estado global: família carregada, perfil (Pai/Mãe/Filho/Comparativo), artefatos, modo estudo e o drawer de detalhes. */
interface Store {
  /** amostras presentes no banco (pai, mãe, filho — a mãe só se gen/mother.csv existir) */
  family: Sample[];
  /** amostras exibidas no perfil atual */
  shown: Sample[];
  profile: Profile;
  setProfile: (p: Profile) => void;
  showArtifacts: boolean;
  setShowArtifacts: (b: boolean) => void;
  studyMode: boolean;
  setStudyMode: (b: boolean) => void;
  /** idioma da interface; trocar remonta o app (os dados são buscados de novo, já traduzidos) */
  lang: Lang;
  setLang: (l: Lang) => void;
  model: string | null;
  setModel: (m: string | null) => void;
  drawer: { variantId?: number; rsid?: string } | null;
  openVariant: (id: number) => void;
  openRsid: (rsid: string) => void;
  closeDrawer: () => void;
}

const Ctx = createContext<Store | null>(null);

/** localStorage pode falhar (modo privado, bloqueio); a preferência é só uma conveniência. */
export function loadPref<T>(key: string, fallback: T): T {
  try {
    const v = localStorage.getItem(key);
    return v == null ? fallback : (JSON.parse(v) as T);
  } catch {
    return fallback;
  }
}
export function savePref(key: string, value: unknown) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    /* ignora */
  }
}

export function StoreProvider({ children }: { children: ReactNode }) {
  const [profile, setProfile] = useState<Profile>("compare");
  const [showArtifacts, setShowArtifacts] = useState(false);
  const [studyMode, setStudy] = useState(() => loadPref("studyMode", true));
  const [model, setModel] = useState<string | null>(null);
  const [drawer, setDrawer] = useState<Store["drawer"]>(null);
  const [family, setFamily] = useState<Sample[]>(["pai", "filho"]);
  const [lang, setLangState] = useState<Lang>(getLang);
  useEffect(() => {
    api.summary().then((s) => {
      const f = (s.family ?? []).filter((x: Sample) => FAMILY.includes(x));
      if (f.length) setFamily(f);
    }).catch(() => { /* banco ausente: mantém o padrão */ });
  }, []);
  const shown = samplesFor(profile !== "compare" && !family.includes(profile) ? "compare" : profile, family);
  return (
    <Ctx.Provider value={{
      family, shown, profile, setProfile, showArtifacts, setShowArtifacts, model, setModel, drawer,
      studyMode, setStudyMode: (b) => { setStudy(b); savePref("studyMode", b); },
      lang, setLang: (l) => { setLangGlobal(l); savePref("lang", l); setDrawer(null); setLangState(l); },
      openVariant: (id) => setDrawer({ variantId: id }),
      openRsid: (rsid) => setDrawer({ rsid }),
      closeDrawer: () => setDrawer(null),
    }}>
      <Fragment key={lang}>{children}</Fragment>
    </Ctx.Provider>
  );
}

export function useStore() {
  const s = useContext(Ctx);
  if (!s) throw new Error("StoreProvider ausente");
  return s;
}
