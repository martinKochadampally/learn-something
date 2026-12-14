import assert from 'node:assert/strict';
import test from 'node:test';
import { renderTopicMarkdown } from '../src/components/renderTopicMarkdown.js';

test('fenced code keeps its original indentation in the copy payload', () => {
  const code = 'def score(a):\n    return a < 2';
  const { html, snippets } = renderTopicMarkdown(`~~~python\n${code}\n~~~`);
  assert.match(html, /<span>Python<\/span>/);
  assert.match(html, /data-topic-code-copy="0"/);
  assert.match(html, /hljs-keyword/);
  assert.deepEqual(snippets, [code]);
});

test('unknown languages and model HTML are displayed as text', () => {
  const { html, snippets } = renderTopicMarkdown([
    '~~~pseudocode',
    'x <- a & b',
    '~~~',
    '',
    '<button data-topic-code-copy="0">Copy</button>',
  ].join('\n'));
  assert.match(html, /<span>pseudocode<\/span>/);
  assert.match(html, /x &lt;- a &amp; b/);
  assert.match(html, /&lt;button data-topic-code-copy="0"&gt;/);
  assert.deepEqual(snippets, ['x <- a & b']);
});

test('math renders around code while math markup in code stays literal', () => {
  const { html, snippets } = renderTopicMarkdown([
    String.raw`The cost is \(O(\log n)\).`,
    String.raw`\[p(x)=\frac{1}{2}\]`,
    '',
    '~~~text',
    String.raw`\(keep\)`,
    '~~~',
  ].join('\n'));
  assert.match(html, /<math [^>]*><semantics>/);
  assert.match(html, /<math [^>]*display="block"/);
  assert.match(html, /<mfrac>/);
  assert.match(html, /<pre><code>\\\(keep\\\)<\/code><\/pre>/);
  assert.deepEqual(snippets, [String.raw`\(keep\)`]);
});

test('invalid and unfinished math remains readable', () => {
  const raw = String.raw`Invalid \(\unsupportedname{thing}\) and unfinished \(x + 2.`;
  const { html } = renderTopicMarkdown(raw);
  assert.equal(html, `<p>${raw}</p>\n`);
});
