// A fake fetch that records each request the typed client sends and answers from a handler.
import { readFileSync } from "node:fs";
import path from "node:path";

const EXAMPLES = path.resolve(__dirname, "..", "..", "contracts", "examples", "bank_agent");

/** A contract example, read in place (SPEC_DECISIONS 15). */
export function example(name: string): unknown {
  return JSON.parse(readFileSync(path.join(EXAMPLES, name), "utf8"));
}

export function json(body: unknown, status = 200, headers: Record<string, string> = {}): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", ...headers },
  });
}

export interface Recorded {
  url: string;
  method: string;
  authorization: string | null;
  body: string;
}

export function fakeFetch(handler: (request: Request) => Response | Promise<Response>) {
  const requests: Recorded[] = [];
  const fetchImpl = async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const request = input instanceof Request ? input : new Request(input, init);
    requests.push({
      url: request.url,
      method: request.method,
      authorization: request.headers.get("Authorization"),
      body: request.method === "GET" ? "" : await request.clone().text(),
    });
    return handler(request);
  };
  return { requests, fetchImpl: fetchImpl as typeof fetch };
}
