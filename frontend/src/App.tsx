import { useEffect, useState } from "react";
import { Spinner, Toast } from "@heroui/react";
import type { Session } from "@supabase/supabase-js";
import { ChatScreen } from "./components/ChatScreen";
import { LoginScreen } from "./components/LoginScreen";
import { applyTheme, storage } from "./lib/storage";
import { supabase, supabaseConfigured } from "./lib/supabase";
import type { User } from "./lib/types";

function toUser(session: Session): User {
  const u = session.user;
  const name = (u.user_metadata?.name as string | undefined)?.trim();
  const email = u.email ?? "";
  return { id: u.id, email, name: name || email.split("@")[0].replace(/[._-]+/g, " ") };
}

export default function App() {
  const [session, setSession] = useState<Session | null | undefined>(undefined); // undefined = still checking
  const [theme, setTheme] = useState<"light" | "dark">(
    () => storage.loadTheme() ?? (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"),
  );

  useEffect(() => applyTheme(theme), [theme]);

  useEffect(() => {
    if (!supabaseConfigured) return;
    supabase.auth.getSession().then(({ data }) => setSession(data.session));
    const { data } = supabase.auth.onAuthStateChange((_event, s) => setSession(s));
    return () => data.subscription.unsubscribe();
  }, []);

  if (!supabaseConfigured) {
    return (
      <main className="flex min-h-dvh items-center justify-center p-6 text-center">
        <div className="max-w-md">
          <h1 className="text-xl font-semibold">Supabase isn't configured</h1>
          <p className="mt-2 text-sm text-muted">
            Create <code>frontend/.env.local</code> with <code>VITE_SUPABASE_URL</code> and <code>VITE_SUPABASE_PUBLISHABLE_KEY</code> (see
            <code> .env.example</code>), then restart <code>npm run dev</code>.
          </p>
        </div>
      </main>
    );
  }

  return (
    <>
      <Toast.Provider placement="bottom" />
      {session === undefined ? (
        <main className="flex min-h-dvh items-center justify-center">
          <Spinner aria-label="Loading" />
        </main>
      ) : session ? (
        <ChatScreen
          key={session.user.id}
          user={toUser(session)}
          theme={theme}
          onToggleTheme={() => {
            const next = theme === "dark" ? "light" : "dark";
            setTheme(next);
            storage.saveTheme(next);
          }}
          onLogout={() => void supabase.auth.signOut()}
        />
      ) : (
        <LoginScreen />
      )}
    </>
  );
}
