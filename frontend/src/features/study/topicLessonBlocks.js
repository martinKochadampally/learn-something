import { marked } from 'marked';

const markerLine = /^ {0,3}\[\[(TRACE|TIMING)\]\][ \t]*$/gm;

export function topicLessonBlocks(text) {
  if (!text.includes('[[TRACE]]') && !text.includes('[[TIMING]]')) {
    return [{ type: 'markdown', text }];
  }

  const tokens = marked.lexer(text);
  const blocks = [];
  const definitions = tokens.filter(token => token.type === 'def').map(token => token.raw.trimEnd());
  let markdown = '';

  function appendMarkdown() {
    if (markdown.trim()) {
      const content = definitions.length ? [markdown, ...definitions].join('\n\n') : markdown;
      blocks.push({ type: 'markdown', text: content });
    }
    markdown = '';
  }

  for (const token of tokens) {
    if (token.type !== 'paragraph') {
      if (token.type !== 'def') markdown += token.raw;
      continue;
    }

    let start = 0;
    for (const marker of token.raw.matchAll(markerLine)) {
      markdown += token.raw.slice(start, marker.index);
      appendMarkdown();
      blocks.push({ type: marker[1].toLowerCase() });
      start = marker.index + marker[0].length;
    }
    markdown += token.raw.slice(start);
  }
  appendMarkdown();
  return blocks.some(block => block.type !== 'markdown') ? blocks : [{ type: 'markdown', text }];
}
