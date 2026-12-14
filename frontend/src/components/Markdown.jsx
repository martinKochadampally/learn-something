import DOMPurify from 'dompurify';
import { marked } from 'marked';

export function Markdown({ text, onLink }) {
  if (!text) return null;
  const html = DOMPurify.sanitize(marked.parse(text), {
    FORBID_TAGS: ['img', 'form', 'input', 'button', 'iframe', 'style', 'video', 'audio', 'source'],
    FORBID_ATTR: ['style', 'src', 'srcset', 'action'],
  });
  return <div className="markdown" dangerouslySetInnerHTML={{ __html: html }} onClick={event => {
    const link = event.target.closest('a');
    if (!link || !onLink) return;
    const href = link.getAttribute('href');
    if (href && onLink(href)) event.preventDefault();
  }} />;
}
