import assert from 'node:assert/strict';
import test from 'node:test';

const CITE_REGEX = /(\[src:[a-zA-Z0-9_\-]+\])/g;

function extractCitationTokens(text) {
  return text
    .split(CITE_REGEX)
    .map((part) => part.match(/^\[src:([a-zA-Z0-9_\-]+)\]$/)?.[1] ?? null)
    .filter(Boolean);
}

test('extractCitationTokens parses inline [src:<id>] references accurately', () => {
  const sample = 'EV sales grew 24% [src:11111111-2222-3333-4444-555555555555] while prices fell [src:src_abc123].';
  const ids = extractCitationTokens(sample);
  assert.deepEqual(ids, ['11111111-2222-3333-4444-555555555555', 'src_abc123']);
});

test('extractCitationTokens returns empty array when prose has no citations', () => {
  assert.deepEqual(extractCitationTokens('Uncited analytical sentence.'), []);
});
