// The WP16 shared components (DESIGN_DIRECTION section 3; SPEC_DECISIONS 131, 134, 139, 140): the
// status pill shows the value exactly, with a decorative icon; the tone map picks colour only and
// falls back to neutral; the mono value copies the value and keeps it whole in its test-id element;
// check evidence is shown as pairs when flat and as JSON otherwise.
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { StatusPill } from "@/components/status/status-pill";
import { toneOf } from "@/components/status/tones";
import { MonoValue } from "@/components/value/mono-value";
import { CheckEvidence } from "@/features/loans/check-evidence";

describe("StatusPill and the tone map", () => {
  it("shows the value as its whole text, with an aria-hidden icon", () => {
    render(<StatusPill value="HELD_LOCAL" testId="pill" />);
    const pill = screen.getByTestId("pill");
    expect(pill.textContent).toBe("HELD_LOCAL");
    expect(pill.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
    expect(pill).toHaveAttribute("data-tone", "attention");
  });

  it.each([
    ["LOCKED", "good"],
    ["COMPLETED", "good"],
    ["PASS", "good"],
    ["OK", "good"],
    ["CONFLICT", "problem"],
    ["FAILED", "problem"],
    ["FAIL", "problem"],
    ["BROKEN", "problem"],
    ["HELD_LOCAL", "attention"],
    ["REVIEWING", "attention"],
    ["LIKELY", "attention"],
    ["PENDING", "neutral"],
    ["RELEASED", "neutral"],
    ["UNKNOWN", "neutral"],
    ["NEW", "neutral"],
  ])("gives %s the %s tone", (value, tone) => {
    expect(toneOf(value)).toBe(tone);
  });

  it("gives a value it does not list, and no value, the neutral tone", () => {
    expect(toneOf("SOMETHING_NEW")).toBe("neutral");
    expect(toneOf(null)).toBe("neutral");
    expect(toneOf(undefined)).toBe("neutral");
  });
});

describe("MonoValue", () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("keeps the whole value as the test-id element's text when truncated", () => {
    const hash = "0123456789abcdef".repeat(4);
    render(<MonoValue value={hash} label="payload hash" testId="hash" truncate />);
    expect(screen.getByTestId("hash").textContent).toBe(hash);
    expect(screen.getByTestId("hash")).toHaveAttribute("title", hash);
  });

  it("copies only the value and says Copied, then clears it", async () => {
    vi.useFakeTimers();
    const writeText = vi.fn(() => Promise.resolve());
    vi.stubGlobal("navigator", { clipboard: { writeText } });
    render(<MonoValue value="ed987fa1" label="loan id" testId="loan" />);
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Copy loan id" }));
    });
    expect(writeText).toHaveBeenCalledWith("ed987fa1");
    expect(screen.getByText("Copied")).toBeInTheDocument();
    expect(screen.getByTestId("loan").textContent).toBe("ed987fa1");
    await act(async () => {
      vi.advanceTimersByTime(1600);
    });
    expect(screen.queryByText("Copied")).toBeNull();
  });
});

describe("CheckEvidence", () => {
  it("shows a flat object as key-value pairs, each value as JSON text", () => {
    render(<CheckEvidence evidence={{ source: "titles", found: false }} label="Evidence" />);
    const list = screen.getByTestId("check-evidence");
    expect(list.tagName).toBe("DL");
    expect(within(list).getByText("source").nextElementSibling).toHaveTextContent('"titles"');
    expect(within(list).getByText("found").nextElementSibling).toHaveTextContent(/^false$/);
  });

  it("shows nested evidence as the whole JSON", () => {
    render(<CheckEvidence evidence={{ title: { lienholder: "x" } }} label="Evidence" />);
    const pre = screen.getByTestId("check-evidence");
    expect(pre.tagName).toBe("PRE");
    expect(pre).toHaveTextContent('"lienholder": "x"');
  });
});
