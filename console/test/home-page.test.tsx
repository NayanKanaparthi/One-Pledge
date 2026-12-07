import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import HomePage from "@/app/page";

describe("home page", () => {
  it("renders the console heading inside the shared layout", () => {
    render(<HomePage />);

    const main = screen.getByRole("main");
    expect(
      within(main).getByRole("heading", { level: 1, name: "OnePledge console" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("banner")).toHaveTextContent("OnePledge");
  });
});
