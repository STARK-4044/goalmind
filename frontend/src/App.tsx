import { useEffect, useState } from "react";
import { Toast } from "@heroui/react";
import { ChatScreen } from "./components/ChatScreen";
import { LoginScreen } from "./components/LoginScreen";
import { applyTheme, storage } from "./lib/storage";
import type { User } from "./lib/types";

export default function App() {
  const [user, setUser] = useState<User | null>(() => storage.loadUser());
  const [theme, setTheme] = useState<"light" | "dark">(
    () => storage.loadTheme() ?? (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"),
  );

  useEffect(() => applyTheme(theme), [theme]);

  return (
    <>
      <Toast.Provider placement="bottom" />
      {user ? (
        <ChatScreen
          user={user}
          theme={theme}
          onToggleTheme={() => {
            const next = theme === "dark" ? "light" : "dark";
            setTheme(next);
            storage.saveTheme(next);
          }}
          onLogout={() => {
            storage.saveUser(null);
            setUser(null);
          }}
        />
      ) : (
        <LoginScreen
          onLogin={(u) => {
            storage.saveUser(u);
            setUser(u);
          }}
        />
      )}
    </>
  );
}
