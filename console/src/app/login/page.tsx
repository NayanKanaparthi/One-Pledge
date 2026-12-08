import Link from "next/link";

import { LogoMark } from "@/components/layout/logo-mark";
import { LINK } from "@/components/ui/controls";
import { LoginForm } from "@/features/auth/login-form";
import { ProductPreview } from "@/features/auth/product-preview/product-preview";
import { cn } from "@/lib/utils";

// The bank login (SPEC 6.2; design SignIn). The browser signs in to the chosen bank directly
// (SPEC_DECISIONS 8). Beside the form, the product preview tells the story with sample data only
// (SPEC_DECISIONS 153).
export default function LoginPage() {
  return (
    <div className="op-grid op-grid-full min-h-screen px-6 pb-16 md:px-10">
      <div className="mx-auto max-w-[1240px]">
        <header className="flex h-[72px] items-center gap-2.5">
          <p className="inline-flex items-center gap-2.5 text-base font-semibold tracking-[-0.01em]">
            <LogoMark />
            OnePledge
          </p>
          <Link href="/operator" className={cn(LINK, "ml-auto text-sm")}>
            Operator sign in
          </Link>
        </header>
        <div className="mt-6 flex flex-wrap items-start gap-14">
          <section aria-label="How OnePledge works" className="max-w-full shrink-0 overflow-x-auto">
            <ProductPreview />
          </section>
          <main className="flex max-w-[420px] flex-[1_1_380px] flex-col gap-7 pt-2">
            <div>
              <h1 className="text-[40px] leading-[44px] font-semibold tracking-[-0.03em]">
                Sign in to a bank
              </h1>
              <p className="text-[40px] leading-[44px] font-semibold tracking-[-0.03em] text-ink-2">
                Each bank sees only its own loans.
              </p>
            </div>
            <LoginForm />
            <p className="font-mono text-[13px] leading-[18px] text-ink-2">
              Sample banks and data. Nothing here is a real loan. This tab keeps one bank login; use
              another tab to sign in to another bank.
            </p>
          </main>
        </div>
      </div>
    </div>
  );
}
