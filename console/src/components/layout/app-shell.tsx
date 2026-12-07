import Link from "next/link";
import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

/** One navigation entry. The entries come from the role map in src/config/roles.ts. */
export interface NavItem {
  href: string;
  label: string;
}

export interface AppShellProps {
  /** The entries to show; an empty list shows no navigation. */
  nav: readonly NavItem[];
  /** The href of the page being shown, marked as the current entry. */
  currentHref?: string;
  /** A short line under the product name, for example the bank and role of the login. */
  context?: string;
  /** A control at the end of the header, for example Sign out. */
  headerAction?: ReactNode;
  children: ReactNode;
}

function Wordmark() {
  return (
    <p className="flex items-center gap-2 text-base font-semibold tracking-tight">
      <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true" focusable="false">
        <rect width="24" height="24" rx="6" fill="var(--ink)" />
        <path d="M8 12.5l2.75 2.75L16 9.5" fill="none" stroke="var(--surface)" strokeWidth="2.25" />
      </svg>
      OnePledge
    </p>
  );
}

/**
 * The frame of every console page (docs/layer3/DESIGN_DIRECTION.md 4.1): skip link, a quiet header
 * with the login's context and Sign out, a left sidebar with the role's screens, and the main
 * content. Bank, operator and auditor pages share it.
 */
export function AppShell({ nav, currentHref, context, headerAction, children }: AppShellProps) {
  return (
    <div className="flex min-h-screen flex-col bg-background text-foreground">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:top-4 focus:left-4 focus:z-10 focus:rounded-md focus:bg-primary focus:px-3 focus:py-2 focus:text-primary-foreground"
      >
        Skip to main content
      </a>
      <header className="border-b border-border bg-sidebar">
        <div className="flex flex-wrap items-center justify-between gap-4 px-5 py-3">
          <div className="flex min-w-0 flex-wrap items-center gap-x-5 gap-y-1">
            <Wordmark />
            {context ? (
              <p className="text-sm text-muted-foreground" data-testid="shell-context">
                {context}
              </p>
            ) : null}
          </div>
          {headerAction}
        </div>
      </header>
      <div className="flex flex-1 flex-col md:flex-row">
        {nav.length > 0 ? (
          <nav
            aria-label="Main"
            className="shrink-0 border-b border-border bg-sidebar px-3 py-3 md:w-52 md:border-r md:border-b-0 md:border-r-[var(--sidebar-line)] md:py-5"
          >
            <ul className="flex flex-wrap gap-0.5 md:block md:space-y-0.5">
              {nav.map((item) => {
                const current = item.href === currentHref;
                return (
                  <li key={item.href}>
                    <Link
                      href={item.href}
                      aria-current={current ? "page" : undefined}
                      className={cn(
                        "block rounded-md px-2.5 py-1.5 text-sm text-ink-muted hover:bg-accent hover:text-ink focus-visible:outline-2 focus-visible:outline-ring",
                        current && "bg-surface font-medium text-ink ring-1 ring-hairline",
                      )}
                    >
                      {item.label}
                    </Link>
                  </li>
                );
              })}
            </ul>
          </nav>
        ) : null}
        <main id="main" tabIndex={-1} className="mx-auto w-full max-w-6xl min-w-0 flex-1 px-6 py-8">
          {children}
        </main>
      </div>
    </div>
  );
}
