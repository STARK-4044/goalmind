import { normalizePlan } from "./api";
import { supabase } from "./supabase";
import type { Chat, Message, Plan } from "./types";

interface MessageRow {
  id: string;
  role: "user" | "assistant";
  text: string;
  plan: Plan | null;
  demo: boolean;
  created_at: string;
}

interface ChatRow {
  id: string;
  title: string;
  updated_at: string;
  messages: MessageRow[];
}

/** All of the signed-in user's chats with their messages (row-level security returns only theirs). */
export async function listChats(): Promise<Chat[]> {
  const { data, error } = await supabase
    .from("chats")
    .select("id, title, updated_at, messages(id, role, text, plan, demo, created_at)")
    .order("updated_at", { ascending: false })
    .order("created_at", { referencedTable: "messages", ascending: true })
    .limit(200);
  if (error) throw error;
  return (data as ChatRow[]).map((c) => ({
    id: c.id,
    title: c.title,
    updatedAt: Date.parse(c.updated_at),
    messages: c.messages.map((m) => ({
      id: m.id,
      role: m.role,
      text: m.text,
      // re-normalize so older or hand-edited rows can never break rendering
      plan: m.plan ? normalizePlan(m.plan, m.plan.goal ?? "") : undefined,
      demo: m.demo,
      createdAt: Date.parse(m.created_at),
    })),
  }));
}

export async function createChat(id: string, title: string) {
  const { error } = await supabase.from("chats").insert({ id, title });
  if (error) throw error;
}

/** Errors are shown in the UI but not saved, so a retry leaves no trace in the history. */
export async function saveMessage(chatId: string, m: Message) {
  if (m.error) return;
  const { error } = await supabase
    .from("messages")
    .insert({ id: m.id, chat_id: chatId, role: m.role, text: m.text, plan: m.plan ?? null, demo: !!m.demo });
  if (error) throw error;
}

export async function deleteChat(id: string) {
  const { error } = await supabase.from("chats").delete().eq("id", id);
  if (error) throw error;
}
