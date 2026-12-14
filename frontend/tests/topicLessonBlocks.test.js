import assert from 'node:assert/strict';
import test from 'node:test';
import { marked } from 'marked';
import { topicLessonBlocks } from '../src/features/study/topicLessonBlocks.js';

test('lesson cards appear between the surrounding Markdown sections', () => {
  const text = 'Try the example.\n[[TRACE]]\nThen do the practice.\n\n [[TIMING]]\n\n## Recap';
  const blocks = topicLessonBlocks(text);

  assert.deepEqual(blocks.map(block => block.type), ['markdown', 'trace', 'markdown', 'timing', 'markdown']);
  assert.deepEqual(blocks.filter(block => block.type === 'markdown').map(block => block.text.trim()), [
    'Try the example.', 'Then do the practice.', '## Recap',
  ]);
});

test('marker-like text stays intact in code and older lessons', () => {
  const text = [
    'See `[[TRACE]]` in this example.',
    '~~~text\n[[TIMING]]\n~~~',
    '    [[TRACE]]',
  ].join('\n\n');

  assert.deepEqual(topicLessonBlocks(text), [{ type: 'markdown', text }]);
});

test('Markdown links resolve across the visual placement line', () => {
  const text = '[First][ref]\n\n[[TRACE]]\n\n[Second][ref]\n\n[ref]: https://example.com';
  const markdown = topicLessonBlocks(text).filter(block => block.type === 'markdown');

  assert.equal(marked.parse(markdown[0].text), '<p><a href="https://example.com">First</a></p>\n');
  assert.equal(marked.parse(markdown[1].text), '<p><a href="https://example.com">Second</a></p>\n');
});
