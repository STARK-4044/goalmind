import type { Settings } from "./types";

const KEYS = {
  settings: "goalmind.settings",
  theme: "goalmind.theme",
} as const;

function read<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : fallback;
  } catch {
    return fallback;
  }
}

function write(key: string, value: unknown) {
  try {
    if (value === null) localStorage.removeItem(key);
    else localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // storage can be full or blocked (private mode); the app keeps working in memory
  }
}

export const DEFAULT_SETTINGS: Settings = {
  serverUrl: "", // empty = same origin, forwarded to the backend by the Vite proxy
  skillLevel: "beginner",
  demoMode: false,
};

export const storage = {
  loadSettings: (): Settings => {
    const { serverUrl, skillLevel, demoMode } = { ...DEFAULT_SETTINGS, ...read<Partial<Settings>>(KEYS.settings, {}) };
    return { serverUrl, skillLevel, demoMode };
  },
  saveSettings: (s: Settings) => write(KEYS.settings, s),
  loadTheme: () => read<"light" | "dark" | null>(KEYS.theme, null),
  saveTheme: (t: "light" | "dark") => write(KEYS.theme, t),
};

export function applyTheme(theme: "light" | "dark") {
  const root = document.documentElement;
  root.classList.toggle("dark", theme === "dark");
  root.dataset.theme = theme;
}

export const uid = () =>
  typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID()
    : `${Date.now()}-${Math.random().toString(36).slice(2)}`;
