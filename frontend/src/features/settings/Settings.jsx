import { useState } from 'react';
import { TopicProgress } from '../study/TopicProgress';
import { FileText, Save, ShieldCheck } from 'lucide-react';
import { operation } from '../../api/client';
import { Button, Failure, Heading, Loading, Pending } from '../../components/Status';
import { Markdown } from '../../components/Markdown';
import { Modal } from '../../components/Modal';
import { useAction, useOperation } from '../../hooks/operations';

const files = {
  profile: ['Student profile', true],
  progress: ['Study progress', false],
  schema: ['Import schema', true],
  ingest_log: ['Import history', false],
  prompt: ['Class teaching strategy', false],
};

export function StudyFile({ kind, course, classId, close }) {
  const [title, editable] = files[kind];
  const params = { course_id: course.id, kind, ...(kind === 'prompt' ? { class_id: classId } : {}) };
  const state = useOperation('file.read', params);
  const action = useAction();
  const [draft, setDraft] = useState(null);
  const [topic, setTopic] = useState(null);
  if (topic) {
    return <TopicProgress courseId={course.id} classId={topic.classId} chatId={topic.chatId} close={() => setTopic(null)} />;
  }

  function openTopicProgress(href) {
    if (kind !== 'progress') return false;
    const match = href.match(/^study\/classes\/([a-f0-9]{32})\/topics\/([a-f0-9]{32})\/progress\.md$/);
    if (!match) return false;
    setTopic({ classId: match[1], chatId: match[2] });
    return true;
  }

  return <Modal title={title} close={close} busy={action.busy}>
    <Pending state={state}>{data => editable
      ? <form className="space-y-3" onSubmit={event => {
        event.preventDefault();
        action.run('Saving file…', async () => {
          await operation('file.write', { ...params, text: draft ?? data.text, revision: data.revision });
          close();
        });
      }}>
        <label>Markdown<textarea rows={14} className="font-mono" value={draft ?? data.text} onChange={event => setDraft(event.target.value)} /></label>
        <Failure error={action.error} retry={action.error?.code === 'conflict' ? () => {
          setDraft(null);
          action.setError(null);
          state.reload();
        } : undefined} />
        {action.busy && <Loading>{action.busy}</Loading>}
        <Button variant="primary" type="submit" disabled={draft == null || !!action.busy}><Save className="size-4" /> Save</Button>
      </form>
      : data.text ? <Markdown text={data.text} onLink={openTopicProgress} /> : <p className="text-sm text-muted">No content yet.</p>}
    </Pending>
  </Modal>;
}

export function CourseSettings({ course, updateCourse, openFile }) {
  const [name, setName] = useState(course.name);
  const [instructions, setInstructions] = useState(course.instructions);
  const [message, setMessage] = useState('');
  const [findings, setFindings] = useState(null);
  const action = useAction();
  return <>
    <Heading title="Course settings" description="Manage how the tutor teaches this course and inspect your study files." />
    <form className="surface mb-5 space-y-4 p-4 sm:p-5" onSubmit={event => {
      event.preventDefault();
      action.run('Saving course…', async () => {
        const result = await operation('course.update', { course_id: course.id, name, instructions });
        updateCourse(result.course);
        setMessage('Course settings saved.');
      });
    }}>
      <label>Course name<input required maxLength={160} value={name} onChange={event => { setName(event.target.value); setMessage(''); }} /></label>
      <label>Teaching instructions<textarea required maxLength={2000} rows={5} value={instructions} onChange={event => { setInstructions(event.target.value); setMessage(''); }} /></label>
      <Button type="submit" variant="primary" disabled={!!action.busy}><Save className="size-4" /> Save settings</Button>
      {message && <p className="text-sm text-emerald-800" role="status">{message}</p>}
    </form>
    <div className="surface divide-y divide-line">
      {Object.entries(files).filter(([kind]) => kind !== 'prompt').map(([kind, [title]]) =>
        <button key={kind} type="button" className="list-row" onClick={() => openFile(kind)}>
          <span className="icon-tile"><FileText className="size-4" /></span>{title}
        </button>)}
      <button type="button" className="list-row" disabled={!!action.busy} onClick={() => action.run('Checking wiki…', async () => {
        const result = await operation('check', { course_id: course.id });
        setFindings(result.findings);
      })}><span className="icon-tile"><ShieldCheck className="size-4" /></span> Check wiki integrity</button>
    </div>
    <div className="mt-4 space-y-3">
      <Failure error={action.error} />
      {action.busy && <Loading>{action.busy}</Loading>}
      {findings && (findings.length
        ? <pre className="surface max-h-80 overflow-auto p-4 text-xs">{JSON.stringify(findings, null, 2)}</pre>
        : <p className="text-sm text-emerald-800" role="status">No integrity issues found.</p>)}
    </div>
  </>;
}

export function Models({ status }) {
  const [selection, setSelection] = useState('');
  const [role, setRole] = useState('primary');
  const [filter, setFilter] = useState('');
  const [logs, setLogs] = useState(null);
  const action = useAction();
  function readLogs(older = false) {
    action.run('Reading logs…', async () => {
      const runId = older ? logs.filter : filter.trim();
      const result = await operation('logs', {
        ...(runId ? { run_id: runId } : {}),
        ...(older ? { before: logs.next_before } : {}),
      });
      setLogs({ ...result, filter: runId, events: older ? [...result.events, ...logs.events] : result.events });
    });
  }
  return <>
    <Heading title="Models & logs" description="Inspect model configuration, usage, and operation history." />
    <Pending state={status}>{data => <div className="mb-5 grid gap-3 sm:grid-cols-2">
      {['primary', 'secondary'].map(key => {
        const model = data[key];
        return <article key={key} className="surface space-y-1 p-4">
          <h2 className="font-semibold capitalize">{key} model</h2>
          <p className="break-words text-sm">{model?.provider ? `${model.provider} / ${model.model}` : 'No model configured'}</p>
          {model?.provider && <p className="text-xs text-muted">{model.hosted ? `Hosted · credentials ${model.credentials ? 'configured' : 'missing'}` : 'Local'}</p>}
        </article>;
      })}
      {data.chat && <p className="surface break-words p-4 text-sm sm:col-span-2">
        <strong className="mr-2 font-semibold">Chat model</strong>
        {data.chat.provider ? `${data.chat.provider} / ${data.chat.model}` : 'No model configured'}
      </p>}
      {data.last_run && <details className="surface p-4 sm:col-span-2">
        <summary className="cursor-pointer font-semibold">Last run usage</summary>
        <p className="mt-2 break-all font-mono text-xs">{data.last_run.run_id}</p>
        <pre className="mt-2 overflow-auto text-xs">{JSON.stringify(data.last_run.usage, null, 2)}</pre>
      </details>}
    </div>}</Pending>
    <form className="surface mb-5 space-y-3 p-4" onSubmit={event => {
      event.preventDefault();
      action.run('Updating model…', async () => {
        status.setData(await operation('model.set', { role, selection }));
        setSelection('');
      });
    }}>
      <h2 className="font-semibold">Session model override</h2>
      <div className="grid gap-3 sm:grid-cols-[8rem_1fr]">
        <label>Role<select value={role} onChange={event => setRole(event.target.value)}><option value="primary">Primary</option><option value="secondary">Secondary</option></select></label>
        <label>Provider and model<input value={selection} onChange={event => setSelection(event.target.value)} placeholder="provider:model or blank to reset" /></label>
      </div>
      <Button type="submit" disabled={!!action.busy}>Update model</Button>
    </form>
    <form className="surface space-y-3 p-4" onSubmit={event => { event.preventDefault(); readLogs(); }}>
      <h2 className="font-semibold">Operation logs</h2>
      <label>Run ID<input value={filter} onChange={event => setFilter(event.target.value)} placeholder="Optional run ID" /></label>
      <Button type="submit" disabled={!!action.busy}>Load logs</Button>
      {logs && (logs.events.length ? <>
        <pre className="max-h-96 overflow-auto rounded-lg bg-slate-900 p-3 text-xs text-slate-100">{logs.events.map(event => JSON.stringify(event)).join('\n\n')}</pre>
        {logs.next_before != null && <Button onClick={() => readLogs(true)} disabled={!!action.busy}>Load older events</Button>}
      </> : <p className="text-sm text-muted">No matching events.</p>)}
    </form>
    <div className="mt-4 space-y-3"><Failure error={action.error} />{action.busy && <Loading>{action.busy}</Loading>}</div>
  </>;
}
