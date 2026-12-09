// The shared layout (SPEC 3; SPEC_DECISIONS 65): landmarks, skip link, current entry, empty nav.
import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { AppShell } from "@/components/layout/app-shell";

const NAV = [
  { href: "/facilities", label: "Facilities" },
  { href: "/tapes", label: "Tapes" },
  { href: "/loans", label: "Loans" },
];

describe("AppShell", () => {
  it("renders banner, navigation and main landmarks around the page", () => {
    render(
      <AppShell nav={NAV} currentHref="/tapes" context="Harbor Bank, analyst">
        <h1>Tapes</h1>
      </AppShell>,
    );

    expect(within(screen.getByRole("banner")).getByText("OnePledge")).toBeInTheDocument();
    expect(screen.getByTestId("shell-context")).toHaveTextContent("Harbor Bank, analyst");
    const nav = screen.getByRole("navigation", { name: "Main" });
    expect(
      within(nav)
        .getAllByRole("link")
        .map((link) => link.textContent),
    ).toEqual(["Facilities", "Tapes", "Loans"]);
    expect(
      within(screen.getByRole("main")).getByRole("heading", { name: "Tapes" }),
    ).toBeInTheDocument();
  });

  it("marks only the current entry with aria-current", () => {
    render(
      <AppShell nav={NAV} currentHref="/loans">
        <p>content</p>
      </AppShell>,
    );

    expect(screen.getByRole("link", { name: "Loans" })).toHaveAttribute("aria-current", "page");
    expect(screen.getByRole("link", { name: "Facilities" })).not.toHaveAttribute("aria-current");
    expect(screen.getByRole("link", { name: "Tapes" })).not.toHaveAttribute("aria-current");
  });

  it("starts with a skip link to the main content", () => {
    const { container } = render(
      <AppShell nav={NAV}>
        <p>content</p>
      </AppShell>,
    );

    const skip = screen.getByRole("link", { name: "Skip to main content" });
    expect(skip).toHaveAttribute("href", "#main");
    expect(container.querySelector("a")).toBe(skip);
    expect(screen.getByRole("main")).toHaveAttribute("id", "main");
  });

  it("shows no navigation and no context line when none is given", () => {
    render(
      <AppShell nav={[]}>
        <p>content</p>
      </AppShell>,
    );

    expect(screen.queryByRole("navigation")).not.toBeInTheDocument();
    expect(screen.queryByTestId("shell-context")).not.toBeInTheDocument();
    expect(screen.getByRole("main")).toHaveTextContent("content");
  });
});
