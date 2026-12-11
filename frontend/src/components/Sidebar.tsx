import { Avatar, Button, Dropdown, Label, ScrollShadow, Separator } from "@heroui/react";
import type { Chat, User } from "../lib/types";
import { DotsIcon, LogoMark, LogoutIcon, MoonIcon, PlusIcon, SettingsIcon, SidebarIcon, SunIcon, TrashIcon } from "./icons";

interface Props {
  user: User;
  chats: Chat[];
  loadingChats?: boolean;
  activeId: string | null;
  theme: "light" | "dark";
  onNewChat: () => void;
  onSelect: (id: string) => void;
  onDelete: (id: string) => void;
  onToggleTheme: () => void;
  onOpenSettings: () => void;
  onLogout: () => void;
  /** desktop only: collapse the sidebar */
  onCollapse?: () => void;
}

function groupByDate(chats: Chat[]) {
  const startOfToday = new Date().setHours(0, 0, 0, 0);
  const day = 86_400_000;
  const groups: [string, Chat[]][] = [
    ["Today", []],
    ["Yesterday", []],
    ["Previous 7 days", []],
    ["Older", []],
  ];
  for (const c of [...chats].sort((a, b) => b.updatedAt - a.updatedAt)) {
    const g = c.updatedAt >= startOfToday ? 0 : c.updatedAt >= startOfToday - day ? 1 : c.updatedAt >= startOfToday - 7 * day ? 2 : 3;
    groups[g][1].push(c);
  }
  return groups.filter(([, list]) => list.length);
}

export function Sidebar(p: Props) {
  const initials = p.user.name
    .split(/\s+/)
    .map((w) => w[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

  return (
    <div className="flex h-full flex-col gap-2 bg-background-secondary p-2">
      <div className="flex items-center justify-between px-2 pt-1">
        <div className="flex items-center gap-2">
          <LogoMark size={26} />
          <span className="font-semibold tracking-tight">GoalMind</span>
        </div>
        {p.onCollapse && (
          <Button isIconOnly size="sm" variant="ghost" aria-label="Close sidebar" onPress={p.onCollapse}>
            <SidebarIcon size={18} />
          </Button>
        )}
      </div>

      <Button variant="ghost" className="justify-start gap-2" onPress={p.onNewChat}>
        <PlusIcon size={18} /> New chat
      </Button>

      <ScrollShadow className="-mx-1 flex-1 overflow-y-auto px-1" size={24}>
        {p.chats.length === 0 ? (
          <p className="px-3 py-6 text-sm text-muted">{p.loadingChats ? "Loading your chats…" : "Your chats will show up here."}</p>
        ) : (
          groupByDate(p.chats).map(([label, list]) => (
            <section key={label} className="mb-3">
              <h2 className="px-3 pt-2 pb-1 text-xs font-medium text-muted">{label}</h2>
              <ul className="flex flex-col">
                {list.map((c) => {
                  const active = c.id === p.activeId;
                  return (
                    <li key={c.id} className="group relative">
                      <button
                        type="button"
                        onClick={() => p.onSelect(c.id)}
                        aria-current={active ? "page" : undefined}
                        className={`w-full truncate rounded-xl px-3 py-2 pr-9 text-left text-sm transition-colors ${
                          active ? "bg-default font-medium" : "hover:bg-default/60"
                        }`}
                      >
                        {c.title}
                      </button>
                      <div
                        className={`absolute top-1/2 right-1 -translate-y-1/2 ${
                          active ? "opacity-100" : "opacity-0 group-hover:opacity-100 focus-within:opacity-100"
                        }`}
                      >
                        <Dropdown>
                          <Button isIconOnly size="sm" variant="ghost" aria-label={`Options for ${c.title}`}>
                            <DotsIcon size={16} />
                          </Button>
                          <Dropdown.Popover placement="bottom end">
                            <Dropdown.Menu onAction={(key) => key === "delete" && p.onDelete(c.id)}>
                              <Dropdown.Item id="delete" textValue="Delete" variant="danger">
                                <TrashIcon size={16} />
                                <Label>Delete</Label>
                              </Dropdown.Item>
                            </Dropdown.Menu>
                          </Dropdown.Popover>
                        </Dropdown>
                      </div>
                    </li>
                  );
                })}
              </ul>
            </section>
          ))
        )}
      </ScrollShadow>

      <Separator />

      <Dropdown>
        <Button variant="ghost" className="h-auto justify-start gap-3 px-2 py-2" aria-label="Account menu">
          <Avatar size="sm" className="bg-default">
            <Avatar.Fallback>{initials || "?"}</Avatar.Fallback>
          </Avatar>
          <span className="flex min-w-0 flex-col items-start text-left">
            <span className="w-full truncate text-sm font-medium capitalize">{p.user.name}</span>
            <span className="w-full truncate text-xs text-muted">{p.user.email}</span>
          </span>
        </Button>
        <Dropdown.Popover placement="top start" className="min-w-56">
          <Dropdown.Menu
            onAction={(key) => {
              if (key === "theme") p.onToggleTheme();
              if (key === "settings") p.onOpenSettings();
              if (key === "logout") p.onLogout();
            }}
          >
            <Dropdown.Item id="theme" textValue="Theme">
              {p.theme === "dark" ? <SunIcon size={16} /> : <MoonIcon size={16} />}
              <Label>{p.theme === "dark" ? "Light mode" : "Dark mode"}</Label>
            </Dropdown.Item>
            <Dropdown.Item id="settings" textValue="Settings">
              <SettingsIcon size={16} />
              <Label>Settings</Label>
            </Dropdown.Item>
            <Separator />
            <Dropdown.Item id="logout" textValue="Log out" variant="danger">
              <LogoutIcon size={16} />
              <Label>Log out</Label>
            </Dropdown.Item>
          </Dropdown.Menu>
        </Dropdown.Popover>
      </Dropdown>
    </div>
  );
}
