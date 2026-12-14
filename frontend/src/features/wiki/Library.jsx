import { useState } from 'react';
import { Citations, Warnings } from './Citations';
import { BookOpen, ExternalLink, FileText, Search, Sparkles, Upload } from 'lucide-react';
import { operation, sourceUrl } from '../../api/client';
import { Button, Empty, Failure, Heading, Loading, Pending } from '../../components/Status';
import { Markdown } from '../../components/Markdown';
import { Modal } from '../../components/Modal';
import { useAction, useOperation } from '../../hooks/operations';

export function PageDialog({ course, page, openPage, close }) {
  const state = useOperation('library.read', { course_id: course.id, path: page });
  function follow(href) {
    if (href.startsWith('#')) return false;
    let resolved;
    try {
      resolved = new URL(href, 'http://study.local/' + page);
    } catch {
      return false;
    }
    if (resolved.origin !== 'http://study.local') return false;
    let path;
    try {
      path = decodeURIComponent(resolved.pathname.slice(1));
    } catch {
      return true;
    }
    if (path.startsWith('wiki/') && path.endsWith('.md')) {
      openPage(path);
    } else if (path.startsWith('raw/')) {
      window.open(sourceUrl(course.id, path + resolved.hash), '_blank', 'noopener,noreferrer');
    }
    return true;
  }

  return <Modal title="Wiki page" close={close}>
    <Pending state={state}>{data => data.absolute_path
      ? <a className="button button-secondary" href={sourceUrl(course.id, page)} target="_blank" rel="noreferrer">Open archived source <ExternalLink className="size-4" /></a>
      : <Markdown text={data.text.replace(/^---\n[\s\S]*?\n---\n/, '')} onLink={follow} />}
    </Pending>
  </Modal>;
}

export function Library({ course, openPage, openUpload }) {
  const state = useOperation('library.list', { course_id: course.id });
  const [filter, setFilter] = useState('');
  const [tab, setTab] = useState('pages');
  const match = value => value.toLowerCase().includes(filter.trim().toLowerCase());
  return <>
    <Heading title="Wiki library" description="Browse your course wiki and the original lecture files.">
      <Button variant="primary" onClick={openUpload}><Upload className="size-4" /> Upload material</Button>
    </Heading>
    <Pending state={state}>{data => {
      const rows = tab === 'pages' ? data.pages : data.sources;
      const visible = rows.filter(item => match(item.title || item.name));
      return <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex gap-1 rounded-xl border border-line bg-white p-1">
            <Button variant={tab === 'pages' ? 'selected' : 'ghost'} aria-pressed={tab === 'pages'} onClick={() => setTab('pages')}>Wiki pages</Button>
            <Button variant={tab === 'sources' ? 'selected' : 'ghost'} aria-pressed={tab === 'sources'} onClick={() => setTab('sources')}>Source files</Button>
          </div>
          <input aria-label="Filter library" placeholder="Filter by title…" className="max-w-64" value={filter} onChange={event => setFilter(event.target.value)} />
        </div>
        {visible.length ? <div className="surface divide-y divide-line">
          {visible.map(item => tab === 'pages'
            ? <button type="button" key={item.path} onClick={() => openPage(item.path)} className="list-row">
              <span className="icon-tile"><BookOpen className="size-4" /></span><span className="min-w-0 flex-1 break-words font-medium">{item.title}</span>
            </button>
            : <a href={sourceUrl(course.id, item.path)} key={item.path} target="_blank" rel="noreferrer" className="list-row">
              <span className="icon-tile"><FileText className="size-4" /></span><span className="min-w-0 flex-1 break-words font-medium">{item.name}</span>
              <ExternalLink className="size-4 text-muted" aria-hidden="true" />
            </a>)}
        </div> : <Empty title={filter ? 'No matching titles' : 'No sources yet'} />}
      </div>;
    }}</Pending>
  </>;
}

export function SearchWiki({ course, openPage, model }) {
  const [query, setQuery] = useState('');
  const [limit, setLimit] = useState('5');
  const [result, setResult] = useState(null);
  const action = useAction();

  function retrieve(mode) {
    if (!query.trim()) return;
    action.run(mode === 'ask' ? 'Generating a cited answer…' : 'Searching the wiki…', async () => {
      setResult(await operation(mode, { course_id: course.id, query: query.trim(), limit: Number(limit) }));
    });
  }

  return <>
    <Heading title="Search wiki" description="Find cited excerpts or ask a question grounded in your course material." />
    <form className="surface mb-5 space-y-4 p-4 sm:p-5" onSubmit={event => {
      event.preventDefault();
      retrieve(event.nativeEvent.submitter?.value || 'search');
    }}>
      <div className="grid gap-3 sm:grid-cols-[1fr_8rem]">
        <label>Query<input required value={query} onChange={event => setQuery(event.target.value)} placeholder="What do you want to find?" /></label>
        <label>Result limit<input type="number" min={1} max={50} required value={limit} onChange={event => setLimit(event.target.value)} /></label>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <Button type="submit" value="search" variant="primary" disabled={!!action.busy}><Search className="size-4" /> Find excerpts</Button>
        <Button type="submit" value="ask" disabled={!!action.busy}><Sparkles className="size-4" /> Ask wiki</Button>
      </div>
      {model?.hosted && <p className="text-xs text-muted">Sends query and wiki excerpts to {model.provider} / {model.model}</p>}
      {action.busy && <Loading>{action.busy}</Loading>}
      <Failure error={action.error} />
    </form>
    {result && <div className="space-y-4">
      {result.answer && <div className="surface space-y-2 p-5"><h2 className="font-semibold">Answer</h2><Markdown text={result.answer} /></div>}
      <Failure error={result.error} />
      <Warnings result={result} />
      {result.results?.length ? <>
        <h2 className="font-semibold">Cited excerpts</h2>
        {result.results.map((item, index) => <article className="surface space-y-3 p-4 sm:p-5" key={index}>
          <button type="button" className="text-link text-left font-semibold" onClick={() => openPage(item.wiki_path)}>[{index + 1}] {item.title}</button>
          <Markdown text={item.excerpt} />
          <Citations entries={[{ ...item, id: index + 1 }]} courseId={course.id} openPage={openPage} />
        </article>)}
      </> : <Empty icon={Search} title="No matching excerpts" />}
    </div>}
  </>;
}
