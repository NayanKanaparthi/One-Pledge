import type { ReactNode } from "react";

import { BankArea } from "@/features/auth/bank-area";

// Every page in this group needs a bank login (SPEC_DECISIONS 75).
export default function BankLayout({ children }: { children: ReactNode }) {
  return <BankArea>{children}</BankArea>;
}
