import { AppShell } from "@/components/layout/app-shell";

export default function HomePage() {
  return (
    <AppShell nav={[]}>
      <h1 className="text-2xl font-semibold tracking-tight">OnePledge console</h1>
      <p className="mt-2 max-w-prose text-muted-foreground">
        Screens for bank analysts and credit officers, the OnePledge operator and the auditor. Each
        screen shows what the bank agents and the registry return.
      </p>
    </AppShell>
  );
}
