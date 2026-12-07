// The upload form on the Tapes screen (SPEC 7 scene 1; SPEC_DECISIONS 79, 80): kinds from roles.ts,
// one multipart POST to the session bank, the progress page on 202, and the bank's errors.
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import TapesPage from "@/app/(bank)/tapes/page";

import { example, json } from "./fake-bank";
import { HARBOR, notFound, renderSignedIn, TOKEN, type Handler } from "./signed-in";

const router = { push: vi.fn(), replace: vi.fn() };
vi.mock("next/navigation", () => ({ useRouter: () => router, usePathname: () => "/tapes" }));

const FACILITY_ID = "e8ed64fc-a2ab-5f75-b8b6-81385d74ce5f";
const CSV = "lender_loan_number,vin\nL-1,ABC\n";
const EMPTY_PAGE = { items: [], total: 0, limit: 50, offset: 0 };

function bank(upload: Handler): Handler {
  return (request, url) => {
    if (url.pathname === "/v1/facilities") return json(example("facilities.response.json"));
    if (url.pathname === "/v1/tapes" && request.method === "GET") return json(EMPTY_PAGE);
    if (url.pathname === "/v1/tapes" && request.method === "POST") return upload(request, url);
    return notFound();
  };
}

async function fillAndSubmit(kind: string) {
  fireEvent.change(await screen.findByTestId("upload-facility"), {
    target: { value: FACILITY_ID },
  });
  fireEvent.change(screen.getByTestId("upload-kind"), { target: { value: kind } });
  fireEvent.change(screen.getByTestId("upload-date"), { target: { value: "2026-09-30" } });
  const file = new File([CSV], "S01_HARBOR-SUMMIT_BACK_BOOK.csv", { type: "text/csv" });
  fireEvent.change(screen.getByTestId("upload-file"), { target: { files: [file] } });
  // jsdom cannot give a file input a value that passes `required`, so the form is submitted
  // directly; a browser validates the four required fields first.
  fireEvent.submit(screen.getByRole("form", { name: "Upload a tape" }));
}

interface Part {
  name: string;
  filename?: string;
  value: string;
}

/** The parts of a multipart body as sent, read from its text. */
function parseMultipart(contentType: string | null, body: string): Part[] {
  const boundary = /boundary=(.+)$/.exec(contentType ?? "")?.[1];
  if (!boundary) throw new Error("not multipart");
  return body
    .split(`--${boundary}`)
    .slice(1, -1)
    .map((chunk) => {
      const [head = "", ...rest] = chunk.replace(/^\r\n/, "").split("\r\n\r\n");
      const name = /name="([^"]+)"/.exec(head)?.[1] ?? "";
      const filename = /filename="([^"]+)"/.exec(head)?.[1];
      const value = rest.join("\r\n\r\n").replace(/\r\n$/, "");
      return filename ? { name, filename, value } : { name, value };
    });
}

/** The values of a select's real choices, without its empty "Choose ..." placeholder. */
function optionValues(testId: string) {
  return within(screen.getByTestId(testId))
    .getAllByRole("option")
    .map((option) => option.getAttribute("value"))
    .filter((value) => value !== "");
}

const kindOptions = () => optionValues("upload-kind");

describe("tape upload", () => {
  beforeEach(() => router.push.mockReset());
  afterEach(() => vi.unstubAllGlobals());

  it("offers an analyst BACK_BOOK and PLEDGE only, never RELEASE", async () => {
    renderSignedIn(
      <TapesPage />,
      "ANALYST",
      bank(() => notFound()),
    );
    await screen.findByTestId("upload-kind");
    expect(kindOptions()).toEqual(["BACK_BOOK", "PLEDGE"]);
  });

  it("offers a credit officer RELEASE as well", async () => {
    renderSignedIn(
      <TapesPage />,
      "CREDIT_OFFICER",
      bank(() => notFound()),
    );
    await screen.findByTestId("upload-kind");
    expect(kindOptions()).toEqual(["BACK_BOOK", "PLEDGE", "RELEASE"]);
  });

  it("lists the facilities the bank returned as the choice", async () => {
    renderSignedIn(
      <TapesPage />,
      "ANALYST",
      bank(() => notFound()),
    );
    await screen.findByTestId("upload-facility");
    expect(optionValues("upload-facility")).toEqual([FACILITY_ID]);
  });

  it("starts with no facility and no kind, and enables Upload only once both are chosen", async () => {
    const { calls } = renderSignedIn(
      <TapesPage />,
      "ANALYST",
      bank(() => json(example("tape_upload.response.json"), 202)),
    );
    const facility = (await screen.findByTestId("upload-facility")) as HTMLSelectElement;
    const kind = screen.getByTestId("upload-kind") as HTMLSelectElement;
    const submit = screen.getByTestId("upload-submit");
    expect(facility.value).toBe("");
    expect(kind.value).toBe("");
    expect(submit).toBeDisabled();

    fireEvent.change(facility, { target: { value: FACILITY_ID } });
    expect(submit).toBeDisabled();
    fireEvent.change(facility, { target: { value: "" } });
    fireEvent.change(kind, { target: { value: "PLEDGE" } });
    expect(submit).toBeDisabled();

    // With the kind alone chosen, a submit (Enter in a field) sends nothing.
    fireEvent.change(screen.getByTestId("upload-date"), { target: { value: "2026-09-30" } });
    const file = new File([CSV], "S07_HARBOR-SUMMIT_PLEDGE.csv", { type: "text/csv" });
    fireEvent.change(screen.getByTestId("upload-file"), { target: { files: [file] } });
    fireEvent.submit(screen.getByRole("form", { name: "Upload a tape" }));
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(calls().filter((call) => call.method === "POST")).toEqual([]);

    fireEvent.change(facility, { target: { value: FACILITY_ID } });
    expect(submit).toBeEnabled();
  });

  it("sends one multipart POST to the session bank and opens the new submission", async () => {
    // jsdom's File loses its bytes when Node's Request serializes jsdom's FormData, so the file part
    // is read from what the console appended; the three text fields are read from the wire.
    const appended = vi.spyOn(FormData.prototype, "append");
    let parts: Part[] = [];
    const { calls } = renderSignedIn(
      <TapesPage />,
      "ANALYST",
      bank(async (request) => {
        parts = parseMultipart(request.headers.get("content-type"), await request.text());
        return json(example("tape_upload.response.json"), 202);
      }),
    );
    await fillAndSubmit("BACK_BOOK");

    await waitFor(() =>
      expect(router.push).toHaveBeenCalledWith("/tapes/a998c317-4917-56ec-a147-64f2358618ad"),
    );
    expect(parts.map(({ name, value }) => [name, name === "file" ? "(file)" : value])).toEqual([
      ["facility_id", FACILITY_ID],
      ["kind", "BACK_BOOK"],
      ["as_of_date", "2026-09-30"],
      ["file", "(file)"],
    ]);
    const filePart = appended.mock.calls.find(([name]) => name === "file");
    expect(filePart?.[2]).toBe("S01_HARBOR-SUMMIT_BACK_BOOK.csv");
    expect(await (filePart?.[1] as File).text()).toBe(CSV);
    appended.mockRestore();
    const posts = calls().filter((call) => call.method === "POST");
    expect(posts).toEqual([
      expect.objectContaining({ url: `${HARBOR}/v1/tapes`, authorization: `Bearer ${TOKEN}` }),
    ]);
  });

  it("shows TAPE_DUPLICATE with a link to the submission the bank named", async () => {
    renderSignedIn(
      <TapesPage />,
      "ANALYST",
      bank(() => json(example("tape_upload.error.duplicate.json"), 409)),
    );
    await fillAndSubmit("PLEDGE");
    expect(await screen.findByTestId("error-code")).toHaveTextContent("TAPE_DUPLICATE");
    expect(screen.getByTestId("error-message")).toHaveTextContent(
      "This file was already uploaded for this facility and kind.",
    );
    expect(screen.getByTestId("duplicate-link")).toHaveAttribute(
      "href",
      "/tapes/a998c317-4917-56ec-a147-64f2358618ad",
    );
    expect(router.push).not.toHaveBeenCalled();
  });

  it("gives no link when the duplicate's detail is not a UUID", async () => {
    const body = example("tape_upload.error.duplicate.json") as {
      error: { details: { issue: string }[] };
    };
    body.error.details[0]!.issue = "../../v1/loans";
    renderSignedIn(
      <TapesPage />,
      "ANALYST",
      bank(() => json(body, 409)),
    );
    await fillAndSubmit("PLEDGE");
    expect(await screen.findByTestId("error-code")).toHaveTextContent("TAPE_DUPLICATE");
    expect(screen.queryByTestId("duplicate-link")).toBeNull();
  });

  it("shows TAPE_TOO_LARGE with the contract's limits", async () => {
    const body = {
      error: {
        code: "TAPE_TOO_LARGE",
        message: "The file exceeds the limit on size, rows, columns or cell length.",
        request_id: "r-413",
      },
    };
    renderSignedIn(
      <TapesPage />,
      "ANALYST",
      bank(() => json(body, 413)),
    );
    await fillAndSubmit("BACK_BOOK");
    expect(await screen.findByTestId("error-code")).toHaveTextContent("TAPE_TOO_LARGE");
    expect(screen.getByTestId("tape-limits")).toHaveTextContent(
      "5 MiB, 20,000 data rows, 64 columns, 512 characters per cell",
    );
    expect(screen.queryByTestId("duplicate-link")).toBeNull();
  });

  it("says the bank did not answer when the upload never arrives", async () => {
    renderSignedIn(
      <TapesPage />,
      "ANALYST",
      bank(() => {
        throw new TypeError("Failed to fetch");
      }),
    );
    await fillAndSubmit("BACK_BOOK");
    expect(await screen.findByTestId("error-message")).toHaveTextContent(
      "The service did not answer.",
    );
  });

  it("shows the tape list as the bank returned it, linking each progress page", async () => {
    renderSignedIn(<TapesPage />, "ANALYST", (request, url) =>
      url.pathname === "/v1/tapes"
        ? json(example("tapes.response.json"))
        : json(example("facilities.response.json")),
    );
    const link = await screen.findByTestId("tape-link");
    expect(link).toHaveTextContent("S03_NORTHGATE_SUMMIT_PLEDGE.csv");
    expect(link).toHaveAttribute("href", "/tapes/a998c317-4917-56ec-a147-64f2358618ad");
    expect(screen.getByTestId("tape-status")).toHaveTextContent("COMPLETED");
  });
});
