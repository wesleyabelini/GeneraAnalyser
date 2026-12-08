// Idioma da interface (pt | en).
// Uso: t("Visão geral", "Overview"). O texto em português vem primeiro, sempre.
// Trocar o idioma remonta o app inteiro (key no StoreProvider), então t() pode ser chamado em qualquer render,
// e também em getters de constantes (ex.: CLASS_META[x].label) sem precisar de hook.
export type Lang = "pt" | "en";

function initial(): Lang {
  try {
    const v = localStorage.getItem("lang");
    if (v === '"pt"' || v === '"en"') return JSON.parse(v) as Lang;
  } catch {
    /* localStorage indisponível */
  }
  return typeof navigator !== "undefined" && !navigator.language?.toLowerCase().startsWith("pt") ? "en" : "pt";
}

let current: Lang = initial();

export const getLang = (): Lang => current;
export function setLangGlobal(l: Lang) {
  current = l;
  document.documentElement.lang = l === "en" ? "en" : "pt-BR";
}
setLangGlobal(current);

/** Escolhe o texto do idioma atual. */
export const t = <T,>(pt: T, en: T): T => (current === "en" ? en : pt);

/** Locale para números e datas. */
export const locale = () => (current === "en" ? "en-US" : "pt-BR");
