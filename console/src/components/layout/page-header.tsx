// The head of a page (design Ledger v4): an optional breadcrumb, the page title at 32/40 with a
// secondary subtitle beside it, an optional meta line under it and an action on the right.
import Link from "next/link";
import type { ReactNode } from "react";

export interface Crumb {
  label: string;
  href?: string;
}

export interface PageHeaderProps {
  title: string;
  subtitle?: string;
  crumbs?: readonly Crumb[];
  /** A line under the title, for example the tape's file name and dates. */
  meta?: ReactNode;
  action?: ReactNode;
}

export function PageHeader({ title, subtitle, crumbs, meta, action }: PageHeaderProps) {
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div className="flex min-w-0 flex-col gap-2">
        {crumbs && crumbs.length > 0 ? (
          <nav aria-label="Breadcrumb" className="text-sm leading-5 text-ink-2">
            {crumbs.map((crumb, i) => (
              <span key={`${crumb.label}#${i}`}>
                {i > 0 ? <span aria-hidden="true"> / </span> : null}
                {crumb.href ? (
                  <Link href={crumb.href} className="hover:text-ink hover:underline">
                    {crumb.label}
                  </Link>
                ) : (
                  <span>{crumb.label}</span>
                )}
              </span>
            ))}
          </nav>
        ) : null}
        <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1">
          <h1 className="text-[32px] leading-10 font-semibold tracking-[-.02em]">{title}</h1>
          {subtitle ? (
            <p className="text-xl leading-7 tracking-[-.01em] text-ink-2">{subtitle}</p>
          ) : null}
        </div>
        {meta ? <div className="text-[15px] leading-6 text-ink-2">{meta}</div> : null}
      </div>
      {action ? <div className="shrink-0">{action}</div> : null}
    </header>
  );
}

/** A section heading with an optional note beside it and an action on the right. */
export function SectionHead({
  id,
  title,
  note,
  action,
}: {
  id: string;
  title: string;
  note?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="mb-4 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
      <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1">
        <h2 id={id} className="text-xl leading-7 font-semibold">
          {title}
        </h2>
        {note ? <p className="text-sm leading-5 text-ink-2">{note}</p> : null}
      </div>
      {action}
    </div>
  );
}
