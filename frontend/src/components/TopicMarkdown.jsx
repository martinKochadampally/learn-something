import DOMPurify from 'dompurify';
import { useMemo, useState } from 'react';
import 'highlight.js/styles/github-dark.css';
import { renderTopicMarkdown } from './renderTopicMarkdown.js';
import './topicMarkdown.css';

export function TopicMarkdown({ text, onLink }) {
  const [copyStatus, setCopyStatus] = useState('');
  const { html, snippets } = useMemo(() => {
    const rendered = renderTopicMarkdown(text ?? '');
    const clean = DOMPurify.sanitize(rendered.html, {
      FORBID_TAGS: ['img', 'form', 'input', 'iframe', 'style', 'video', 'audio', 'source'],
      FORBID_ATTR: ['style', 'src', 'srcset', 'action', 'formaction'],
    });
    return { html: clean, snippets: rendered.snippets };
  }, [text]);

  if (!text) return null;
  return <>
    <div className="markdown topic-markdown" dangerouslySetInnerHTML={{ __html: html }} onClick={async event => {
      const copy = event.target.closest('button[data-topic-code-copy]');
      if (copy) {
        const snippet = snippets[Number(copy.dataset.topicCodeCopy)];
        if (snippet === undefined) return;
        try {
          await navigator.clipboard.writeText(snippet);
          copy.textContent = 'Copied';
          setCopyStatus('Code copied to the clipboard.');
        } catch {
          setCopyStatus('Copy failed. Select the code to copy it manually.');
        }
        return;
      }
      const link = event.target.closest('a');
      if (!link || !onLink) return;
      const href = link.getAttribute('href');
      if (href && onLink(href)) event.preventDefault();
    }} />
    {snippets.length > 0 && <p role="status" className={copyStatus.startsWith('Copy failed') ? 'text-sm text-muted' : 'sr-only'}>
      {copyStatus}
    </p>}
  </>;
}
