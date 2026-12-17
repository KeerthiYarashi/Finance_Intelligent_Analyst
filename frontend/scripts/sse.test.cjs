const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const ts = require('typescript');
const source = fs.readFileSync(path.join(__dirname, '../src/lib/sse.ts'), 'utf8');
const compiled = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } });
const exported = {};
new Function('exports', compiled.outputText)(exported);
const { consumeSSE } = exported;
function stream(chunks) {
  return new ReadableStream({ start(controller) { chunks.forEach(chunk => controller.enqueue(chunk)); controller.close(); } });
}
const encode = text => new TextEncoder().encode(text);

test('fragmented UTF-8 and event boundaries preserve tokens and completion', async () => {
  const bytes = encode('data: {"type":"token","token":"₹90 📊"}\r\n\r\ndata: {"type":"done","answer":"₹90 📊"}\r\n\r\n');
  const events = [];
  await consumeSSE(stream(Array.from(bytes, byte => Uint8Array.of(byte))), e => events.push(e));
  assert.equal(events[0].token, '₹90 📊');
  assert.equal(events[1].type, 'done');
});
test('handles batched status, comments, metadata, tokens and final event without newline', async () => {
  const events = [];
  await consumeSSE(stream([encode(': heartbeat\n\ndata: {"type":"status","message":"Searching"}\n\ndata: {"type":"metadata","cached":true}\n\ndata: {"type":"token","token":"Answer"}\n\ndata: {"type":"done"}')]), e => events.push(e));
  assert.deepEqual(events.map(e => e.type), ['status', 'metadata', 'token', 'done']);
  assert.equal(events[1].cached, true);
});
test('server errors propagate instead of being swallowed', async () => {
  await assert.rejects(consumeSSE(stream([encode('data: {"type":"error","message":"Provider unavailable"}\n\n')]), () => {}), /Provider unavailable/);
});
test('a disconnected stream cannot appear completed', async () => {
  await assert.rejects(consumeSSE(stream([encode('data: {"type":"token","token":"Partial"}\n\n')]), () => {}), /before the answer finished/);
});
test('malformed events and callback errors propagate', async () => {
  await assert.rejects(consumeSSE(stream([encode('data: invalid\n\n')]), () => {}), SyntaxError);
  await assert.rejects(consumeSSE(stream([encode('data: {"type":"done"}\n\n')]), () => { throw new Error('render failed'); }), /render failed/);
});
test('reader aborts remain observable to the caller', async () => {
  const aborted = new ReadableStream({ start(controller) { controller.error(new DOMException('Cancelled', 'AbortError')); } });
  await assert.rejects(consumeSSE(aborted, () => {}), {name: 'AbortError'});
});
