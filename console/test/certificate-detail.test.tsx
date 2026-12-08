// The certificate detail (SPEC 7 scene 2; SPEC_DECISIONS 88): the bank's answer, the signature and
// body hash as text, the signed body as returned. The console checks nothing.
import { act, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import CertificateDetailPage from "@/app/(bank)/certificates/[certificateId]/page";

import { example, json } from "./fake-bank";
import { HARBOR, notFound, renderSignedIn } from "./signed-in";

const ID = "2426ba86-decd-54ff-a844-9f712adb8354";
const params = { certificateId: ID };
const router = { push: vi.fn(), replace: vi.fn() };
vi.mock("next/navigation", () => ({
  useRouter: () => router,
  usePathname: () => `/certificates/${params.certificateId}`,
  useParams: () => params,
}));

type Detail = {
  certificate: Record<string, unknown>;
  body: Record<string, unknown>;
  signature: string;
};
const DETAIL = example("certificate.response.json") as Detail;

async function settle() {
  for (let i = 0; i < 10; i++) {
    await act(async () => {
      await new Promise((resolve) => setImmediate(resolve));
    });
  }
}

describe("certificate detail", () => {
  beforeEach(() => {
    params.certificateId = ID;
  });
  afterEach(() => vi.unstubAllGlobals());

  it("shows the fields, signature, body hash and the signed body as the bank returned them", async () => {
    const { calls } = renderSignedIn(<CertificateDetailPage />, "ANALYST", () => json(DETAIL));
    await settle();
    expect(calls().map((c) => c.url)).toEqual([`${HARBOR}/v1/certificates/${ID}`]);
    expect(screen.getByTestId("certificate-signature")).toHaveTextContent(DETAIL.signature);
    expect(screen.getByTestId("field-body_hash")).toHaveTextContent(
      String(DETAIL.certificate.body_hash),
    );
    expect(screen.getByTestId("field-signing_key_id")).toHaveTextContent("registry-test-vector-1");
    expect(screen.getByTestId("certificate-verified")).toHaveTextContent(
      "VERIFIED, 2026-10-22T14:03:13Z",
    );
    const body = screen.getByTestId("certificate-body");
    expect(JSON.parse(body.textContent!)).toEqual(DETAIL.body);
    expect(body).toHaveAttribute("tabindex", "0");
  });

  it("shows a certificate the bank could not verify as No, with its reason", async () => {
    const bad = {
      ...DETAIL,
      certificate: { ...DETAIL.certificate, verified: false, failure_reason: "BAD_SIGNATURE" },
    };
    renderSignedIn(<CertificateDetailPage />, "ANALYST", () => json(bad));
    await settle();
    expect(screen.getByTestId("certificate-verified")).toHaveTextContent("NOT_VERIFIED");
    expect(screen.getByTestId("certificate-failure")).toHaveTextContent("BAD_SIGNATURE");
  });

  it("shows the contract error and no certificate data on 404", async () => {
    renderSignedIn(<CertificateDetailPage />, "ANALYST", () => notFound());
    await settle();
    expect(screen.getByTestId("error-code")).toHaveTextContent("NOT_FOUND");
    expect(screen.queryByTestId("certificate-signature")).toBeNull();
    expect(screen.queryByTestId("certificate-body")).toBeNull();
  });

  it("makes no call for an id that is not a UUID", async () => {
    params.certificateId = "../tapes";
    const { calls } = renderSignedIn(<CertificateDetailPage />, "ANALYST", () => notFound());
    await settle();
    expect(screen.getByTestId("not-found")).toBeInTheDocument();
    expect(calls()).toEqual([]);
  });

  it("is not available to an auditor and requests nothing", async () => {
    const { calls } = renderSignedIn(<CertificateDetailPage />, "ADMIN", () => json(DETAIL));
    await settle();
    expect(screen.getByTestId("screen-not-available")).toBeInTheDocument();
    expect(calls()).toEqual([]);
  });
});
