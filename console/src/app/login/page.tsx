import { AppShell } from "@/components/layout/app-shell";
import { LoginForm } from "@/features/auth/login-form";

// The bank login (SPEC 6.2). The browser signs in to the chosen bank directly (SPEC_DECISIONS 8).
export default function LoginPage() {
  return (
    <AppShell nav={[]}>
      <h1 className="text-2xl font-semibold tracking-tight">Sign in to a bank</h1>
      <p className="mt-2 max-w-prose text-muted-foreground">
        This tab keeps one bank login. Use another tab to sign in to another bank.
      </p>
      <LoginForm />
    </AppShell>
  );
}
