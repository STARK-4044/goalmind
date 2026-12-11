import { useEffect, useMemo, useRef, useState } from "react";
import { Button, Chip, Drawer, toast } from "@heroui/react";
import { ApiError, historyFor, requestPlan, type Turn } from "../lib/api";
import * as db from "../lib/chats";
import { storage, uid } from "../lib/storage";
import type { Chat, Message, Settings, User } from "../lib/types";
import { Composer } from "./Composer";
import { BookIcon, CodeIcon, LogoMark, MenuIcon, PlusIcon, RocketIcon, SidebarIcon, TargetIcon } from "./icons";
import { MessageList } from "./MessageList";
import { SettingsModal } from "./SettingsModal";
import { Sidebar } from "./Sidebar";

interface Props {
  user: User;
  theme: "light" | "dark";
  onToggleTheme: () => void;
  onLogout: () => void;
}

const SUGGESTIONS = [
  { icon: CodeIcon, text: "Build a recipe manager web app and deploy it" },
  { icon: BookIcon, text: "Learn Python with no prior experience in 6 weeks" },
  { icon: RocketIcon, text: "Start a home bakery in Kochi with an online presence" },
  { icon: TargetIcon, text: "Build a smart plant watering system with an ESP32" },
];

const titleFrom = (text: string) => (text.length > 42 ? `${text.slice(0, 40).trimEnd()}…` : text);

export function ChatScreen({ user, theme, onToggleTheme, onLogout }: Props) {
  const [chats, setChats] = useState<Chat[]>([]);
  const [loadingChats, setLoadingChats] = useState(true);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [settings, setSettings] = useState<Settings>(() => storage.loadSettings());
  const [loading, setLoading] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(true); // desktop
  const [drawerOpen, setDrawerOpen] = useState(false); // mobile
  const [settingsOpen, setSettingsOpen] = useState(false);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => storage.saveSettings(settings), [settings]);

  // Load this user's chats from Supabase once
  useEffect(() => {
    let cancelled = false;
    db.listChats()
      .then((list) => !cancelled && setChats(list))
      .catch((e: Error) => toast.danger(`Couldn't load your chats: ${e.message}`))
      .finally(() => !cancelled && setLoadingChats(false));
    return () => {
      cancelled = true;
    };
  }, []);

  // Writes for the same chat run in order (the chat row must exist before its messages)
  const queues = useRef(new Map<string, Promise<void>>());
  function persist(chatId: string, write: () => Promise<void>) {
    const next = (queues.current.get(chatId) ?? Promise.resolve())
      .then(write)
      .catch((e: Error) => {
        toast.danger(`Couldn't save to your account: ${e.message}`);
      });
    queues.current.set(chatId, next);
  }

  const active = useMemo(() => chats.find((c) => c.id === activeId) ?? null, [chats, activeId]);

  function newChat() {
    abortRef.current?.abort();
    setActiveId(null);
    setDrawerOpen(false);
  }

  function append(chatId: string, msg: Message) {
    setChats((cs) => cs.map((c) => (c.id === chatId ? { ...c, messages: [...c.messages, msg], updatedAt: Date.now() } : c)));
    persist(chatId, () => db.saveMessage(chatId, msg));
  }

  async function ask(goal: string, chatId: string, history: Turn[]) {
    const controller = new AbortController();
    abortRef.current = controller;
    setLoading(true);
    try {
      const { plan, reply, demo } = await requestPlan(goal, settings, controller.signal, history);
      append(chatId, { id: uid(), role: "assistant", text: reply ?? "", plan, demo, createdAt: Date.now() });
    } catch (e) {
      if ((e as Error).name === "AbortError") return;
      const message = e instanceof ApiError ? e.message : "Something went wrong. Try again.";
      append(chatId, { id: uid(), role: "assistant", text: "", error: message, createdAt: Date.now() });
    } finally {
      if (abortRef.current === controller) abortRef.current = null;
      setLoading(false);
    }
  }

  function send(text: string) {
    const userMsg: Message = { id: uid(), role: "user", text, createdAt: Date.now() };
    const history = active ? historyFor(active.messages) : [];
    let chatId = activeId;
    if (!chatId) {
      chatId = uid();
      const id = chatId;
      const chat: Chat = { id, title: titleFrom(text), messages: [userMsg], updatedAt: Date.now() };
      setChats((cs) => [chat, ...cs]);
      setActiveId(id);
      persist(id, () => db.createChat(id, chat.title));
      persist(id, () => db.saveMessage(id, userMsg));
    } else {
      append(chatId, userMsg);
    }
    void ask(text, chatId, history);
  }

  function retry() {
    if (!active) return;
    const lastUser = [...active.messages].reverse().find((m) => m.role === "user");
    if (!lastUser) return;
    // drop the failed reply, then ask again
    setChats((cs) => cs.map((c) => (c.id === active.id ? { ...c, messages: c.messages.filter((m) => !m.error) } : c)));
    const before = active.messages.slice(0, active.messages.lastIndexOf(lastUser));
    void ask(lastUser.text, active.id, historyFor(before));
  }

  function deleteChat(id: string) {
    setChats((cs) => cs.filter((c) => c.id !== id));
    if (id === activeId) setActiveId(null);
    persist(id, () => db.deleteChat(id));
    toast("Chat deleted");
  }

  const sidebar = (collapsible: boolean) => (
    <Sidebar
      user={user}
      chats={chats}
      loadingChats={loadingChats}
      activeId={activeId}
      theme={theme}
      onNewChat={newChat}
      onSelect={(id) => {
        setActiveId(id);
        setDrawerOpen(false);
      }}
      onDelete={deleteChat}
      onToggleTheme={onToggleTheme}
      onOpenSettings={() => {
        setDrawerOpen(false);
        setSettingsOpen(true);
      }}
      onLogout={onLogout}
      onCollapse={collapsible ? () => setSidebarOpen(false) : undefined}
    />
  );

  return (
    <div className="flex h-dvh overflow-hidden bg-background">
      {/* Desktop sidebar */}
      {sidebarOpen && <aside className="hidden w-[260px] shrink-0 border-r border-border md:block">{sidebar(true)}</aside>}

      {/* Mobile sidebar */}
      <Drawer>
        <Drawer.Backdrop isOpen={drawerOpen} onOpenChange={setDrawerOpen}>
          <Drawer.Content placement="left" className="w-[280px] max-w-[85vw]">
            <Drawer.Dialog aria-label="Chats" className="h-full p-0">
              {sidebar(false)}
            </Drawer.Dialog>
          </Drawer.Content>
        </Drawer.Backdrop>
      </Drawer>

      <main className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-14 shrink-0 items-center gap-1 px-2 sm:px-3">
          <Button isIconOnly variant="ghost" className="md:hidden" aria-label="Open chats" onPress={() => setDrawerOpen(true)}>
            <MenuIcon size={20} />
          </Button>
          {!sidebarOpen && (
            <Button isIconOnly variant="ghost" className="hidden md:inline-flex" aria-label="Open sidebar" onPress={() => setSidebarOpen(true)}>
              <SidebarIcon size={18} />
            </Button>
          )}
          <span className="px-2 text-lg font-semibold tracking-tight">GoalMind</span>
          {settings.demoMode && (
            <Chip size="sm" color="warning" variant="soft" className="cursor-pointer" onClick={() => setSettingsOpen(true)}>
              Demo mode
            </Chip>
          )}
          <div className="ml-auto">
            <Button isIconOnly variant="ghost" aria-label="New chat" onPress={newChat} className={active ? "" : "invisible"}>
              <PlusIcon size={20} />
            </Button>
          </div>
        </header>

        {active ? (
          <>
            <div className="flex-1 overflow-y-auto">
              <MessageList messages={active.messages} loading={loading} onRetry={retry} />
            </div>
            <Composer loading={loading} onSend={send} onStop={() => abortRef.current?.abort()} />
          </>
        ) : (
          <div className="flex flex-1 flex-col items-center justify-center gap-8 overflow-y-auto px-4 pb-8">
            <div className="flex flex-col items-center gap-3 text-center">
              <LogoMark size={40} />
              <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">
                What do you want to achieve, <span className="capitalize">{user.name.split(" ")[0]}</span>?
              </h1>
              <p className="max-w-md text-sm text-muted">Describe a goal and GoalMind turns it into ordered steps with a clear finish line for each.</p>
            </div>
            <div className="w-full max-w-3xl">
              <Composer loading={loading} onSend={send} onStop={() => abortRef.current?.abort()} autoFocus />
              <div className="mx-auto mt-2 grid max-w-3xl grid-cols-1 gap-2 px-4 sm:grid-cols-2 sm:px-6">
                {SUGGESTIONS.map(({ icon: Icon, text }) => (
                  <button
                    key={text}
                    type="button"
                    onClick={() => send(text)}
                    className="flex items-start gap-3 rounded-2xl border border-border px-4 py-3 text-left text-sm transition-colors hover:bg-default/60"
                  >
                    <Icon size={18} className="mt-0.5 shrink-0 text-muted" />
                    <span>{text}</span>
                  </button>
                ))}
              </div>
            </div>
          </div>
        )}
      </main>

      <SettingsModal isOpen={settingsOpen} onOpenChange={setSettingsOpen} settings={settings} onSave={setSettings} />
    </div>
  );
}
