/** Incremental SSE framing; network chunks need not align with events or UTF-8. */
export async function consumeSSE(
  stream: ReadableStream<Uint8Array>,
  onEvent: (event: Record<string, unknown>) => void,
): Promise<void> {
  const reader = stream.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let completed = false;
  const dispatch = (frame: string) => {
    const data = frame.split(/\r?\n/)
      .filter((line) => line.startsWith("data:"))
      .map((line) => line.slice(5).replace(/^ /, "")).join("\n");
    if (!data) return;
    const event = JSON.parse(data) as Record<string, unknown>;
    if (event.type === "error") throw new Error(String(event.message || "Stream failed."));
    if (event.type === "done") completed = true;
    onEvent(event);
  };
  try {
    while (!completed) {
      const { done, value } = await reader.read();
      buffer += done ? decoder.decode() : decoder.decode(value, { stream: true });
      let boundary: RegExpExecArray | null;
      while ((boundary = /\r?\n\r?\n/.exec(buffer))) {
        const frame = buffer.slice(0, boundary.index);
        buffer = buffer.slice(boundary.index + boundary[0].length);
        dispatch(frame);
        if (completed) break;
      }
      if (done) {
        if (!completed && buffer.trim()) dispatch(buffer);
        if (!completed) throw new Error("The connection ended before the answer finished. Please retry.");
        break;
      }
    }
  } finally {
    try { await reader.cancel(); } catch { /* Already closed or aborted. */ }
    reader.releaseLock();
  }
}
