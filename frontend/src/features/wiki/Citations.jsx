import { sourceUrl } from '../../api/client';

export function Citations({ entries, courseId, openPage }) {
  if (!entries?.length) return null;
  return <details className="citation-group">
    <summary>Sources ({entries.length})</summary>
    <ul className="mt-3 space-y-3">
      {entries.map((citation, index) => <li key={index} className="space-y-1">
        <button type="button" className="text-link text-left font-medium" onClick={() => openPage(citation.wiki_path)}>
          [{citation.id ?? index + 1}] {citation.title}
        </button>
        {(citation.sources || citation.citations)?.map((source, sourceIndex) =>
          <a key={sourceIndex} className="text-link block pl-5" href={sourceUrl(courseId, source.raw_link)} target="_blank" rel="noreferrer">
            {source.filename} · {source.kind} {source.number}
          </a>,
        )}
      </li>)}
    </ul>
  </details>;
}

export function Warnings({ result }) {
  if (!result?.truncated && !result?.warnings?.length) return null;
  return <ul className="list-disc space-y-1 pl-5 text-xs leading-5 text-amber-800">
    {result.truncated && <li>Search reached its traversal limit.</li>}
    {result.warnings?.map((warning, index) => <li key={index}>{warning}</li>)}
  </ul>;
}
