// The Certificates screen lists what the bank returned, for all submissions or one, and never puts
// anything but a UUID in the bank URL (SPEC 7 scene 1; SPEC_DECISIONS 78).
import { act, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import CertificatesPage from "@/app/(bank)/certificates/page";

import { example, json } from "./fake-bank";
import { HARBOR, renderSignedIn } from "./signed-in";

const query = { value: "" };
const router = { push: vi.fn(), replace: vi.fn() };
vi.mock("next/navigation", () => ({
  useRouter: () => router,
  usePathname: () => "/certificates",
  useSearchParams: () => new URLSearchParams(query.value),
}));

const ID = "a998c317-4917-56ec-a147-64f2358618ad";

async function settle() {
  for (let i = 0; i < 10; i++) {
    await act(async () => {
      await new Promise((resolve) => setImmediate(resolve));
    });
  }
}

describe("certificates screen", () => {
  beforeEach(() => {
    query.value = "";
  });
  afterEach(() => vi.unstubAllGlobals());

  it("lists every certificate as the bank returned it", async () => {
    const { calls } = renderSignedIn(<CertificatesPage />, "ANALYST", () =>
      json(example("certificates.response.json")),
    );
    await settle();
    expect(calls().map((c) => c.url)).toEqual([`${HARBOR}/v1/certificates?offset=0`]);
    expect(screen.getByTestId("certificate-id")).toHaveTextContent(
      "2426ba86-decd-54ff-a844-9f712adb8354",
    );
    expect(screen.getByTestId("certificate-verified")).toHaveTextContent(
      "VERIFIED, 2026-10-22T14:03:13Z",
    );
    for (const [field, value] of [
      ["checked", "3"],
      ["locked", "2"],
      ["held", "1"],
      ["released", "0"],
      ["rejected", "0"],
    ])
      expect(screen.getByTestId(`summary-${field}`)).toHaveTextContent(value!);
    expect(screen.getByText("registry-test-vector-1")).toBeInTheDocument();
  });

  it("links each certificate id to its detail page", async () => {
    renderSignedIn(<CertificatesPage />, "ANALYST", () =>
      json(example("certificates.response.json")),
    );
    await settle();
    expect(screen.getByTestId("certificate-id")).toHaveAttribute(
      "href",
      "/certificates/2426ba86-decd-54ff-a844-9f712adb8354",
    );
  });

  it("shows a certificate the bank could not verify as not verified, with its reason", async () => {
    const page = example("certificates.response.json") as {
      items: { verified: boolean; failure_reason: string | null }[];
    };
    page.items[0]!.verified = false;
    page.items[0]!.failure_reason = "SIGNATURE_INVALID";
    renderSignedIn(<CertificatesPage />, "ANALYST", () => json(page));
    await settle();
    expect(screen.getByTestId("certificate-verified")).toHaveTextContent(
      "NOT_VERIFIED, 2026-10-22T14:03:13Z, SIGNATURE_INVALID",
    );
  });

  it("asks only for one submission's certificates when the URL names it", async () => {
    query.value = `submission_id=${ID}`;
    const { calls } = renderSignedIn(<CertificatesPage />, "CREDIT_OFFICER", () =>
      json(example("certificates.response.json")),
    );
    await settle();
    expect(calls().map((c) => c.url)).toEqual([
      `${HARBOR}/v1/certificates?offset=0&submission_id=${ID}`,
    ]);
    expect(screen.getByTestId("certificates-filter")).toHaveTextContent(ID);
  });

  it("refuses a submission_id that is not a UUID without calling the bank", async () => {
    query.value = "submission_id=1HGCM82633A004352";
    const { calls } = renderSignedIn(<CertificatesPage />, "ANALYST", () =>
      json(example("certificates.response.json")),
    );
    await settle();
    expect(screen.getByTestId("not-found")).toBeInTheDocument();
    expect(calls()).toEqual([]);
  });

  it("says when the bank holds no certificate yet", async () => {
    renderSignedIn(<CertificatesPage />, "ANALYST", () =>
      json({ items: [], total: 0, limit: 50, offset: 0 }),
    );
    await settle();
    expect(screen.getByTestId("empty-state")).toHaveTextContent(
      "The bank holds no certificate yet.",
    );
  });
});
