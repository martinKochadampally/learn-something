import highlight from 'highlight.js/lib/core';
import bash from 'highlight.js/lib/languages/bash';
import cpp from 'highlight.js/lib/languages/cpp';
import java from 'highlight.js/lib/languages/java';
import javascript from 'highlight.js/lib/languages/javascript';
import json from 'highlight.js/lib/languages/json';
import python from 'highlight.js/lib/languages/python';
import sql from 'highlight.js/lib/languages/sql';
import typescript from 'highlight.js/lib/languages/typescript';
import katex from 'katex';
import { Marked } from 'marked';

for (const [name, definition] of Object.entries({ bash, cpp, java, javascript, json, python, sql, typescript })) {
  highlight.registerLanguage(name, definition);
}

function escapeHtml(text) {
  return text.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;');
}

function renderMath({ raw, formula, display }) {
  const fallback = escapeHtml(raw);
  if (!formula?.trim()) return display ? `<p>${fallback}</p>\n` : fallback;
  try {
    const math = katex.renderToString(formula.trim(), {
      displayMode: display,
      maxExpand: 100,
      maxSize: 10,
      output: 'mathml',
      trust: false,
    });
    return display ? `<div class="topic-display-math">${math}</div>\n` : math;
  } catch {
    return display ? `<p>${fallback}</p>\n` : fallback;
  }
}

const displayMath = {
  name: 'topicDisplayMath',
  level: 'block',
  start(source) {
    const index = source.search(/\n {0,3}(?:\\\[|\$\$)/);
    if (index >= 0) return index + 1;
  },
  tokenizer(source) {
    const match = /^ {0,3}\\\[([\s\S]+?)\\\][\t ]*(?:\n|$)/.exec(source)
      ?? /^ {0,3}\$\$([\s\S]+?)\$\$[\t ]*(?:\n|$)/.exec(source)
      ?? /^ {0,3}\\\[[^\n]*(?:\n|$)/.exec(source);
    if (match) return { type: 'topicDisplayMath', raw: match[0], formula: match[1], display: true };
  },
  renderer: renderMath,
};

const inlineMath = {
  name: 'topicInlineMath',
  level: 'inline',
  start(source) {
    const index = source.search(/\\\(|\$(?![\s$])/);
    if (index >= 0) return index;
  },
  tokenizer(source) {
    const match = /^\\\((.+?)\\\)/.exec(source)
      ?? /^\$(?![\s$])([^$\n]*?\S)\$(?![\d$])/.exec(source)
      ?? /^\\\(/.exec(source);
    if (match) return { type: 'topicInlineMath', raw: match[0], formula: match[1], display: false };
  },
  renderer: renderMath,
};

export function renderTopicMarkdown(text) {
  const snippets = [];
  const markdown = new Marked({
    extensions: [displayMath, inlineMath],
    renderer: {
      html({ text }) {
        return escapeHtml(text);
      },
      code({ text, lang, codeBlockStyle }) {
        if (codeBlockStyle === 'indented') return false;
        const language = lang?.split(/\s/u, 1)[0] ?? '';
        const languageInfo = highlight.getLanguage(language);
        const label = languageInfo?.name ?? (language || 'Code');
        const code = languageInfo ? highlight.highlight(text, { language }).value : escapeHtml(text);
        const index = snippets.push(text) - 1;
        return `<figure class="topic-code"><figcaption class="topic-code-header">
          <span>${escapeHtml(label)}</span>
          <button type="button" data-topic-code-copy="${index}" aria-label="Copy code">Copy</button>
        </figcaption><pre><code>${code}</code></pre></figure>\n`;
      },
    },
  });

  return { html: markdown.parse(text), snippets };
}
