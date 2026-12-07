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

/** The frame of every console page: skip link, header, navigation and main content. */
export function AppShell({ nav, currentHref, context, headerAction, children }: AppShellProps) {
  return (
    <div className="flex min-h-screen flex-col bg-background text-foreground">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:rounded-md focus:bg-primary focus:px-3 focus:py-2 focus:text-primary-foreground"
      >
        Skip to main content
      </a>
      <header className="border-b border-border">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-6 py-4">
          <div>
            <p className="text-lg font-semibold tracking-tight">OnePledge</p>
            {context ? (
              <p className="text-sm text-muted-foreground" data-testid="shell-context">
                {context}
              </p>
            ) : null}
          </div>
          {nav.length > 0 ? (
            <nav aria-label="Main">
              <ul className="flex flex-wrap gap-1">
                {nav.map((item) => {
                  const current = item.href === currentHref;
                  return (
                    <li key={item.href}>
                      <Link
                        href={item.href}
                        aria-current={current ? "page" : undefined}
                        className={cn(
                          "rounded-md px-3 py-2 text-sm font-medium hover:bg-accent hover:text-accent-foreground focus-visible:outline-2 focus-visible:outline-ring",
                          current && "bg-accent text-accent-foreground",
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
          {headerAction}
        </div>
      </header>
      <main id="main" tabIndex={-1} className="mx-auto w-full max-w-6xl flex-1 px-6 py-8">
        {children}
      </main>
    </div>
  );
}
