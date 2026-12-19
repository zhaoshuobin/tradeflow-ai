import { clearAuthToken, getAuthToken } from "@/api/token";

export interface SseFrame {
  event: string;
  data: string;
}

export interface PostSseOptions {
  url: string;
  body: Record<string, unknown>;
  headers?: Record<string, string>;
  signal?: AbortSignal;
  onEvent: (frame: SseFrame) => void;
}

/**
 * Native fetch + ReadableStream SSE client for POST JSON endpoints.
 * Handles sticky packets (multiple events per chunk), split packets across chunks,
 * multi-byte UTF-8 boundaries, and AbortController cancellation.
 */
export async function streamPostSse(options: PostSseOptions): Promise<void> {
  const token = getAuthToken();
  const response = await fetch(options.url, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(options.headers ?? {}),
    },
    body: JSON.stringify(options.body),
    signal: options.signal,
  });

  if (response.status === 401) {
    clearAuthToken();
    if (window.location.pathname !== "/login") {
      window.location.assign("/login");
    }
  }

  if (!response.ok) {
    const errText = await response.text().catch(() => response.statusText);
    throw new Error(errText || `SSE request failed with HTTP ${response.status}`);
  }

  if (!response.body) {
    throw new Error("ReadableStream is not supported in this browser environment.");
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";

  const dispatchBlock = (rawBlock: string): void => {
    const trimmed = rawBlock.trim();
    if (!trimmed) return;

    let eventName = "message";
    const dataLines: string[] = [];

    for (const line of trimmed.split("\n")) {
      if (line.startsWith(":")) {
        // SSE comment / keep-alive heartbeat
        continue;
      }
      if (line.startsWith("event:")) {
        eventName = line.slice(6).trim();
      } else if (line.startsWith("data:")) {
        dataLines.push(line.slice(5).trimStart());
      }
    }

    if (dataLines.length > 0) {
      options.onEvent({
        event: eventName,
        data: dataLines.join("\n"),
      });
    }
  };

  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) {
        break;
      }

      buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");

      let separatorIndex = buffer.indexOf("\n\n");
      while (separatorIndex !== -1) {
        const block = buffer.slice(0, separatorIndex);
        buffer = buffer.slice(separatorIndex + 2);
        dispatchBlock(block);
        separatorIndex = buffer.indexOf("\n\n");
      }
    }

    // Flush any remaining UTF-8 bytes and final frame without trailing \n\n
    buffer += decoder.decode().replace(/\r\n/g, "\n");
    if (buffer.trim()) {
      dispatchBlock(buffer);
    }
  } finally {
    reader.releaseLock();
  }
}
