-- GoalMind database schema for Supabase.
-- Run once: Supabase dashboard -> SQL Editor -> New query -> paste this file -> Run.
-- Safe to run again: every statement checks whether the object already exists.

-- Chats: one row per conversation, owned by the signed-in user
create table if not exists public.chats (
  id          uuid primary key default gen_random_uuid(),
  user_id     uuid not null default auth.uid() references auth.users (id) on delete cascade,
  title       text not null check (char_length(title) between 1 and 200),
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now()
);

-- Messages: the user's goals and GoalMind's plans (plan is stored as JSON)
create table if not exists public.messages (
  id          uuid primary key default gen_random_uuid(),
  chat_id     uuid not null references public.chats (id) on delete cascade,
  user_id     uuid not null default auth.uid() references auth.users (id) on delete cascade,
  role        text not null check (role in ('user', 'assistant')),
  text        text not null default '' check (char_length(text) <= 4000),
  plan        jsonb,
  demo        boolean not null default false,
  created_at  timestamptz not null default now()
);

create index if not exists chats_user_updated_idx on public.chats (user_id, updated_at desc);
create index if not exists messages_chat_created_idx on public.messages (chat_id, created_at);

-- Row-level security: every user can only see and change their own rows.
-- The browser uses the publishable key, so these policies are what protect the data.
alter table public.chats enable row level security;
alter table public.messages enable row level security;

drop policy if exists "own chats: select" on public.chats;
drop policy if exists "own chats: insert" on public.chats;
drop policy if exists "own chats: update" on public.chats;
drop policy if exists "own chats: delete" on public.chats;
create policy "own chats: select" on public.chats for select to authenticated using ((select auth.uid()) = user_id);
create policy "own chats: insert" on public.chats for insert to authenticated with check ((select auth.uid()) = user_id);
create policy "own chats: update" on public.chats for update to authenticated
  using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);
create policy "own chats: delete" on public.chats for delete to authenticated using ((select auth.uid()) = user_id);

drop policy if exists "own messages: select" on public.messages;
drop policy if exists "own messages: insert" on public.messages;
drop policy if exists "own messages: delete" on public.messages;
create policy "own messages: select" on public.messages for select to authenticated using ((select auth.uid()) = user_id);
-- a message can only be added to a chat the same user owns
create policy "own messages: insert" on public.messages for insert to authenticated with check (
  (select auth.uid()) = user_id
  and exists (select 1 from public.chats c where c.id = chat_id and c.user_id = (select auth.uid()))
);
create policy "own messages: delete" on public.messages for delete to authenticated using ((select auth.uid()) = user_id);

-- Keep chats.updated_at current whenever a message is added, so the sidebar sorts correctly
create or replace function public.touch_chat() returns trigger
language plpgsql security invoker set search_path = '' as $$
begin
  update public.chats set updated_at = now() where id = new.chat_id;
  return new;
end;
$$;

drop trigger if exists messages_touch_chat on public.messages;
create trigger messages_touch_chat after insert on public.messages
  for each row execute function public.touch_chat();
