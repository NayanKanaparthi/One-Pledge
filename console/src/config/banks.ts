// The three banks of the stack and the base URL the browser calls for each (SPEC 6.2;
// SPEC_DECISIONS 8, 71). The URLs are public and inlined at build time; each is read by its
// literal name, the only form Next inlines. next.config.ts sets them.

export type BankCode = "HARBOR" | "NORTHGATE" | "CALDER";

export interface Bank {
  code: BankCode;
  label: string;
  baseUrl: string;
}

export const BANKS: readonly Bank[] = [
  { code: "HARBOR", label: "Harbor", baseUrl: process.env.NEXT_PUBLIC_BANK_HARBOR_URL ?? "" },
  {
    code: "NORTHGATE",
    label: "Northgate",
    baseUrl: process.env.NEXT_PUBLIC_BANK_NORTHGATE_URL ?? "",
  },
  { code: "CALDER", label: "Calder", baseUrl: process.env.NEXT_PUBLIC_BANK_CALDER_URL ?? "" },
];

/** The bank with this code, or undefined for a code the console does not know. */
export function bankByCode(code: string): Bank | undefined {
  return BANKS.find((bank) => bank.code === code);
}
