import { useState } from "react";
import { Button, Card, FieldError, Form, Input, Label, Link, TextField } from "@heroui/react";
import type { User } from "../lib/types";
import { EyeIcon, EyeOffIcon, LogoMark } from "./icons";

interface Props {
  /**
   * Called after a successful sign-in. The GoalMind backend has no user accounts yet
   * (it only checks an API key), so this screen signs in locally. Replace `authenticate`
   * below with a call to your real auth API when you add one.
   */
  onLogin: (user: User) => void;
}

async function authenticate(mode: "signin" | "signup", email: string, _password: string, name: string): Promise<User> {
  await new Promise((r) => setTimeout(r, 500));
  const fallbackName = email.split("@")[0].replace(/[._-]+/g, " ");
  return { email, name: (mode === "signup" && name.trim()) || fallbackName };
}

export function LoginScreen({ onLogin }: Props) {
  const [mode, setMode] = useState<"signin" | "signup">("signin");
  const [showPassword, setShowPassword] = useState(false);
  const [pending, setPending] = useState(false);
  const signup = mode === "signup";

  async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = new FormData(e.currentTarget);
    setPending(true);
    try {
      const user = await authenticate(mode, String(data.get("email")), String(data.get("password")), String(data.get("name") ?? ""));
      onLogin(user);
    } finally {
      setPending(false);
    }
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
                validate={(v) => (v.length > 0 && v.length < 8 ? "Use at least 8 characters." : null)}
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
          <Link className="text-sm font-medium" onPress={() => setMode(signup ? "signin" : "signup")}>
            {signup ? "Sign in" : "Create an account"}
          </Link>
        </p>
      </div>
    </main>
  );
}
