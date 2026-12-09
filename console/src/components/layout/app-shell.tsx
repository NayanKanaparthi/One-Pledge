import Link from "next/link";
import type { ReactNode } from "react";

import { Toaster } from "@/components/feedback/toast";
import { cn } from "@/lib/utils";

import { LogoMark } from "./logo-mark";

/** One navigation entry. The entries come from the role map in src/config/roles.ts. */
export interface NavItem {
  href: string;
  label: string;
}

export interface AppShellProps {
  /** The entries to show; an empty list shows no navigation. */
  nav: readonly NavItem[];
  /** The path of the page being shown; the entry it falls under is marked current. */
  currentHref?: string;
  /** The login's context on the right, for example "Harbor Bank · Analyst · email". */
  context?: string;
  /** A control at the end of the header, for example Sign out. */
  headerAction?: ReactNode;
  children: ReactNode;
}

function isCurrent(href: string, path: string | undefined): boolean {
  return path !== undefined && (path === href || path.startsWith(`${href}/`));
}

function Plus({ className }: { className: string }) {
  return (
    <svg
      viewBox="0 0 11 11"
      aria-hidden="true"
      focusable="false"
      className={cn("pointer-events-none absolute size-[11px] text-[#bdb8ad]", className)}
    >
      <path d="M5.5 0v11M0 5.5h11" stroke="currentColor" />
    </svg>
  );
}

/**
 * The frame of every console page (design Ledger v4): skip link, a sticky top bar with the accent
 * mark, the role's screens as tabs with an underlined current tab, the login's context and Sign out,
 * then the page on the canvas with the grid fading out under its top. Bank, operator and auditor
 * pages share it.
 */
export function AppShell({ nav, currentHref, context, headerAction, children }: AppShellProps) {
  return (
    <div className="flex min-h-screen flex-col bg-background text-foreground">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:top-4 focus:left-4 focus:z-10 focus:rounded-lg focus:bg-accent focus:px-3 focus:py-2 focus:text-white"
      >
        Skip to main content
      </a>
      <header className="sticky top-0 z-[5] flex min-h-[60px] flex-wrap items-center gap-x-8 border-b border-line bg-white/95 px-6 backdrop-blur-sm md:px-10">
        <p className="inline-flex items-center gap-2.5 text-base font-semibold tracking-[-.01em]">
          <LogoMark />
          OnePledge
        </p>
        {nav.length > 0 ? (
          <nav aria-label="Main" className="flex gap-6 self-stretch overflow-x-auto">
            {nav.map((item) => {
              const current = isCurrent(item.href, currentHref);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  aria-current={current ? "page" : undefined}
                  className={cn(
                    "inline-flex min-h-[58px] items-center border-b-2 border-transparent text-sm text-ink-2 transition-colors duration-150 hover:text-ink",
                    current && "border-accent font-semibold text-accent hover:text-accent",
                  )}
                >
                  {item.label}
                </Link>
              );
            })}
          </nav>
        ) : null}
        <div className="ml-auto flex items-center gap-8 py-2">
          {context ? (
            <p className="text-[13px] leading-[18px] text-ink-2" data-testid="shell-context">
              {context}
            </p>
          ) : null}
          {headerAction}
        </div>
      </header>
      <div className="op-grid flex-1">
        <Plus className="top-[140px] left-[75px]" />
        <Plus className="top-[300px] right-[75px]" />
        <main
          id="main"
          tabIndex={-1}
          className="mx-auto w-full max-w-[1240px] min-w-0 px-6 pt-12 pb-20 focus:outline-none md:px-10"
        >
          {children}
        </main>
      </div>
      <Toaster />
    </div>
  );
}
