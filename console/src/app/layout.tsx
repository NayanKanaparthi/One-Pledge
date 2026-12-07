import type { Metadata } from "next";
import type { ReactNode } from "react";

import "@fontsource-variable/inter";
import "@fontsource-variable/geist-mono";

import "./globals.css";

export const metadata: Metadata = {
  title: "OnePledge console",
  description: "Bank, operator and auditor screens for the OnePledge demo.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body className="antialiased">{children}</body>
    </html>
  );
}
