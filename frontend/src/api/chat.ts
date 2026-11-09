import {
  API_BASE,
  ApiError,
  UNAUTHORIZED_EVENT,
  getAuthToken,
  setAuthToken,
} from "@/api/client";
import type { ChatStreamPayload, SourceEvent } from "@/types";

interface StreamHandlers {
  onToken: (token: string) => void;
  onSources: (event: SourceEvent) => void;
  onError: (message: string) => void;
}

interface StreamEvent {
  event: string;
  data: string;
}

function parseEvent(raw: string): StreamEvent | null {
  let event = "message";
  const dataLines: string[] = [];

  for (const line of raw.split(/\r?\n/)) {
    if (line.startsWith("event:")) {
      event = line.slice(6).trim();
    } else if (line.startsWith("data:")) {
      dataLines.push(line.slice(5).trimStart());
    }
  }

  if (dataLines.length === 0) {
    return null;
  }
  return { event, data: dataLines.join("\n") };
}

export async function streamChat(
  payload: ChatStreamPayload,
  handlers: StreamHandlers,
  signal?: AbortSignal,
): Promise<void> {
  let response: Response;
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    Accept: "text/event-stream",
  };
  const token = getAuthToken();
  if (token) headers.Authorization = `Bearer ${token}`;

  try {
    response = await fetch(`${API_BASE}/chat/stream`, {
      method: "POST",
      headers,
      body: JSON.stringify(payload),
      signal,
    });
  } catch (error) {
    if (signal?.aborted) return;
    throw new ApiError(
      "Impossible de joindre l'API DocMind. Vérifiez que le backend est démarré.",
      0,
    );
  }

  if (response.status === 401) {
    setAuthToken(null);
    window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
  }

  if (!response.ok) {
    let detail = `Erreur HTTP ${response.status}`;
    try {
      const body: unknown = await response.json();
      if (
        typeof body === "object" &&
        body !== null &&
        "detail" in body &&
        typeof body.detail === "string"
      ) {
        detail = body.detail;
      }
    } catch {
      // Keep the generic HTTP error when the body is not JSON.
    }
    throw new ApiError(detail, response.status);
  }

  if (!response.body) {
    throw new ApiError("Le flux de réponse est vide.", response.status);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    let chunk: ReadableStreamReadResult<Uint8Array>;
    try {
      chunk = await reader.read();
    } catch {
      if (signal?.aborted) return;
      throw new ApiError("La connexion au flux a été interrompue.", 0);
    }

    if (chunk.done) break;
    buffer += decoder.decode(chunk.value, { stream: true });

    let boundary = /\r?\n\r?\n/.exec(buffer);
    while (boundary) {
      const raw = buffer.slice(0, boundary.index);
      buffer = buffer.slice(boundary.index + boundary[0].length);
      const parsed = parseEvent(raw);

      if (parsed) {
        let data: unknown;
        try {
          data = JSON.parse(parsed.data);
        } catch {
          data = null;
        }

        if (parsed.event === "token" && typeof data === "object" && data !== null) {
          if ("token" in data && typeof data.token === "string") {
            handlers.onToken(data.token);
          }
        } else if (parsed.event === "sources" && typeof data === "object" && data !== null) {
          handlers.onSources(data as SourceEvent);
        } else if (parsed.event === "error") {
          const message =
            typeof data === "object" &&
            data !== null &&
            "detail" in data &&
            typeof data.detail === "string"
              ? data.detail
              : "La génération a échoué.";
          handlers.onError(message);
          await reader.cancel();
          return;
        }
      }

      boundary = /\r?\n\r?\n/.exec(buffer);
    }
  }
}
