import { createClient, isAuthApiError, type AuthError } from "@supabase/supabase-js";

const url = import.meta.env.VITE_SUPABASE_URL as string | undefined;
const key = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY as string | undefined;

export const supabaseConfigured = Boolean(url && key);

// The publishable key is safe in the browser: row-level security in supabase/schema.sql
// limits every signed-in user to their own rows.
export const supabase = createClient(url ?? "http://localhost", key ?? "missing", {
  auth: { persistSession: true, autoRefreshToken: true, detectSessionInUrl: true },
});

/** Current access token (refreshed automatically), for calls to the GoalMind model server. */
export async function accessToken(): Promise<string | null> {
  const { data } = await supabase.auth.getSession();
  return data.session?.access_token ?? null;
}

/** Plain-language messages for the auth errors people actually hit. */
export function authMessage(error: AuthError | Error): string {
  if (isAuthApiError(error)) {
    switch (error.code) {
      case "invalid_credentials":
        return "Wrong email or password.";
      case "email_not_confirmed":
        return "Confirm your email first. Check your inbox for the link.";
      case "user_already_exists":
        return "An account with this email already exists. Sign in instead.";
      case "weak_password":
        return "That password is too weak. Use at least 8 characters with a mix of letters and numbers.";
      case "email_address_invalid":
        return "That email address isn't valid.";
      case "over_email_send_rate_limit":
      case "over_request_rate_limit":
        return "Too many attempts. Wait a few minutes and try again.";
      case "signup_disabled":
        return "Sign-ups are turned off for this app.";
    }
  }
  // Some responses carry no error code, only Supabase's message text
  if (/invalid login credentials/i.test(error.message)) return "Wrong email or password.";
  if (/email not confirmed/i.test(error.message)) return "Confirm your email first. Check your inbox for the link.";
  if (/already registered|already exists/i.test(error.message)) return "An account with this email already exists. Sign in instead.";
  if (/fetch|network/i.test(error.message)) return "Can't reach Supabase. Check your internet connection.";
  return error.message || "Something went wrong. Try again.";
}
