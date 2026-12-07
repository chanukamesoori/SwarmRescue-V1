import type { Snapshot } from "./types";

export async function request<T = Snapshot>(
  path: string,
  body?: unknown,
): Promise<T> {
  const response = await fetch(`/api/simulation/${path}`, {
    method: body === undefined ? "GET" : "POST",
    headers:
      body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(
      typeof error.detail === "string"
        ? error.detail
        : `Request rejected (${response.status}). Check scenario values.`,
    );
  }
  return response.json() as Promise<T>;
}

export function filterMessages(
  messages: import("./types").Message[],
  agent: string,
  kind: string,
) {
  return messages.filter(
    (m) =>
      (!agent ||
        m.sender === agent ||
        m.recipient === agent ||
        m.recipient === "*") &&
      (!kind || m.performative === kind),
  );
}
