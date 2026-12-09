// The sign-in product preview (design Preview; SPEC_DECISIONS 153): it plays the seven steps by
// itself, pauses and plays, shows a chosen step and pauses, opens on the last step paused under
// reduced motion, and asks no service for anything.
import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ProductPreview } from "@/features/auth/product-preview/product-preview";
import { CAPTIONS } from "@/features/auth/product-preview/story";
import { STEP_MS } from "@/features/auth/product-preview/use-preview";

function reducedMotion(reduce: boolean) {
  vi.stubGlobal("matchMedia", (query: string) => ({
    matches: reduce && query.includes("reduce"),
    media: query,
    addEventListener: () => undefined,
    removeEventListener: () => undefined,
  }));
}

function caption() {
  return screen.getByText((_, node) => node?.tagName === "P" && node.hasAttribute("aria-live"));
}

function wait(ms: number) {
  act(() => {
    vi.advanceTimersByTime(ms);
  });
}

describe("product preview", () => {
  let fetchSpy: ReturnType<typeof vi.fn>;
  beforeEach(() => {
    vi.useFakeTimers();
    fetchSpy = vi.fn();
    vi.stubGlobal("fetch", fetchSpy);
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("plays a step every 3.2 seconds, pauses and plays again, and calls nothing", () => {
    reducedMotion(false);
    render(<ProductPreview />);
    expect(caption()).toHaveTextContent(`1/7${CAPTIONS[0]}`);
    expect(caption()).toHaveAttribute("aria-live", "off");
    wait(STEP_MS);
    expect(caption()).toHaveTextContent(`2/7${CAPTIONS[1]}`);
    fireEvent.click(screen.getByRole("button", { name: "Pause the preview" }));
    expect(caption()).toHaveAttribute("aria-live", "polite");
    wait(STEP_MS * 3);
    expect(caption()).toHaveTextContent(`2/7${CAPTIONS[1]}`);
    fireEvent.click(screen.getByRole("button", { name: "Play the preview" }));
    wait(STEP_MS);
    expect(caption()).toHaveTextContent(`3/7${CAPTIONS[2]}`);
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it("shows a chosen step and pauses there", () => {
    reducedMotion(false);
    render(<ProductPreview />);
    fireEvent.click(screen.getByRole("button", { name: "Show step 5" }));
    expect(caption()).toHaveTextContent(`5/7${CAPTIONS[4]}`);
    expect(screen.getByRole("button", { name: "Show step 5" })).toHaveAttribute(
      "aria-current",
      "step",
    );
    expect(screen.getAllByText("CONFLICT")).toHaveLength(1);
    wait(STEP_MS * 2);
    expect(caption()).toHaveTextContent(`5/7${CAPTIONS[4]}`);
    expect(screen.getByRole("button", { name: "Play the preview" })).toBeInTheDocument();
  });

  it("opens on the last step, paused, under reduced motion", () => {
    reducedMotion(true);
    render(<ProductPreview />);
    expect(caption()).toHaveTextContent(`7/7${CAPTIONS[6]}`);
    expect(screen.getByText("CHECKPOINT_SIGNED")).toBeInTheDocument();
    wait(STEP_MS * 2);
    expect(caption()).toHaveTextContent(`7/7${CAPTIONS[6]}`);
    expect(screen.getByRole("button", { name: "Play the preview" })).toBeInTheDocument();
  });
});
