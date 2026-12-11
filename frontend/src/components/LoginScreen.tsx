import { useState } from "react";
import { Alert, Button, Card, FieldError, Form, Input, Label, Link, TextField } from "@heroui/react";
import { authMessage, supabase } from "../lib/supabase";
import { EyeIcon, EyeOffIcon, LogoMark, MailIcon } from "./icons";

type Mode = "signin" | "signup";

/** Sign in / create account with Supabase Auth. App.tsx switches to the chat once a session exists. */
export function LoginScreen() {
  const [mode, setMode] = useState<Mode>("signin");
  const [showPassword, setShowPassword] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [checkEmail, setCheckEmail] = useState<string | null>(null);
  const signup = mode === "signup";

  function switchMode(next: Mode) {
    setMode(next);
    setError(null);
  }

  async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = new FormData(e.currentTarget);
    const email = String(data.get("email")).trim();
    const password = String(data.get("password"));
    setPending(true);
    setError(null);
    try {
      if (signup) {
        const { data: res, error } = await supabase.auth.signUp({
          email,
          password,
          options: {
            data: { name: String(data.get("name") ?? "").trim() },
            emailRedirectTo: window.location.origin,
          },
        });
        if (error) throw error;
        // With "Confirm email" on (Supabase's default) there's no session until the link is clicked
        if (!res.session) setCheckEmail(email);
      } else {
        const { error } = await supabase.auth.signInWithPassword({ email, password });
        if (error) throw error;
      }
    } catch (err) {
      setError(authMessage(err as Error));
    } finally {
      setPending(false);
    }
  }

  if (checkEmail) {
    return (
      <main className="flex min-h-dvh items-center justify-center bg-background-secondary px-4 py-10">
        <Card className="w-full max-w-sm">
          <Card.Content className="flex flex-col items-center gap-4 py-6 text-center">
            <span className="flex size-12 items-center justify-center rounded-full bg-default">
              <MailIcon size={22} />
            </span>
            <div>
              <h1 className="text-xl font-semibold">Check your email</h1>
              <p className="mt-1 text-sm text-muted">
                We sent a confirmation link to <span className="font-medium text-foreground">{checkEmail}</span>. Open it on this device to
                finish creating your account.
              </p>
            </div>
            <Button
              variant="secondary"
              onPress={() => {
                setCheckEmail(null);
                switchMode("signin");
              }}
            >
              Back to sign in
            </Button>
          </Card.Content>
        </Card>
      </main>
    );
  }

  return (
    <main className="flex min-h-dvh items-center justify-center bg-background-secondary px-4 py-10">
      <div className="flex w-full max-w-sm flex-col items-center gap-6">
        <div className="flex flex-col items-center gap-3 text-center">
          <LogoMark size={44} />
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">{signup ? "Create your account" : "Welcome back"}</h1>
            <p className="mt-1 text-sm text-muted">
              {signup ? "Start turning goals into plans with GoalMind." : "Sign in to continue to GoalMind."}
            </p>
          </div>
        </div>

        <Card className="w-full">
          <Card.Content>
            <Form className="flex flex-col gap-4" onSubmit={handleSubmit}>
              {error && (
                <Alert status="danger">
                  <Alert.Indicator />
                  <Alert.Content>
                    <Alert.Description>{error}</Alert.Description>
                  </Alert.Content>
                </Alert>
              )}

              {signup && (
                <TextField name="name" autoComplete="name" isRequired>
                  <Label>Name</Label>
                  <Input placeholder="Your name" />
                  <FieldError>Enter your name.</FieldError>
                </TextField>
              )}

              <TextField name="email" type="email" autoComplete="email" isRequired>
                <Label>Email</Label>
                <Input placeholder="you@example.com" />
                <FieldError>Enter a valid email address.</FieldError>
              </TextField>

              <TextField
                name="password"
                type={showPassword ? "text" : "password"}
                autoComplete={signup ? "new-password" : "current-password"}
                isRequired
                validate={(v) => (signup && v.length > 0 && v.length < 8 ? "Use at least 8 characters." : null)}
              >
                <Label>Password</Label>
                <div className="relative">
                  <Input placeholder={signup ? "At least 8 characters" : "Your password"} className="w-full pr-10" />
                  <Button
                    isIconOnly
                    size="sm"
                    variant="ghost"
                    aria-label={showPassword ? "Hide password" : "Show password"}
                    className="absolute top-1/2 right-1 -translate-y-1/2"
                    onPress={() => setShowPassword((s) => !s)}
                  >
                    {showPassword ? <EyeOffIcon size={16} /> : <EyeIcon size={16} />}
                  </Button>
                </div>
                <FieldError />
              </TextField>

              <Button type="submit" variant="primary" fullWidth isPending={pending} className="mt-1">
                {signup ? "Create account" : "Continue"}
              </Button>
            </Form>
          </Card.Content>
        </Card>

        <p className="text-sm text-muted">
          {signup ? "Already have an account?" : "New to GoalMind?"}{" "}
          <Link className="text-sm font-medium" onPress={() => switchMode(signup ? "signin" : "signup")}>
            {signup ? "Sign in" : "Create an account"}
          </Link>
        </p>
      </div>
    </main>
  );
}
