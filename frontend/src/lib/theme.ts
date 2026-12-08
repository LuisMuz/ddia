/** Day or night chart. Follows the system until the learner picks one; the choice is kept in localStorage. */
import { useSyncExternalStore } from "react";

export type Theme = "day" | "night";

const KEY = "ddia-theme";
const EVENT = "ddia-theme-change";
const META = { day: "#EEF1EC", night: "#142030" } as const;

function stored(): Theme | null {
  try {
    const value = localStorage.getItem(KEY);
    return value === "day" || value === "night" ? value : null;
  } catch {
    return null;
  }
}

function systemTheme(): Theme {
  return typeof window.matchMedia === "function" && window.matchMedia("(prefers-color-scheme: dark)").matches
    ? "night"
    : "day";
}

export function currentTheme(): Theme {
  return stored() ?? systemTheme();
}

export function setTheme(theme: Theme): void {
  try {
    localStorage.setItem(KEY, theme);
  } catch {
    // Private mode: the choice lasts for this page only.
  }
  document.documentElement.dataset.theme = theme;
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", META[theme]);
  window.dispatchEvent(new Event(EVENT));
}

function subscribe(onChange: () => void): () => void {
  window.addEventListener(EVENT, onChange);
  const media =
    typeof window.matchMedia === "function" ? window.matchMedia("(prefers-color-scheme: dark)") : null;
  media?.addEventListener("change", onChange);
  return () => {
    window.removeEventListener(EVENT, onChange);
    media?.removeEventListener("change", onChange);
  };
}

export function useTheme(): Theme {
  return useSyncExternalStore(subscribe, currentTheme, () => "day");
}
