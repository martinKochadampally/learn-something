import { useState } from 'react';
import { FileUp, GitCompareArrows, Link2, Upload } from 'lucide-react';
import { operation, upload } from '../../api/client';
import { Button, Failure, Loading } from '../../components/Status';
import { Modal } from '../../components/Modal';
import { useAction } from '../../hooks/operations';

export function ImportDialog({ course, close, complete, model }) {
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState(null);
  const [diff, setDiff] = useState(null);
  const [name, setName] = useState('');
  const [instructions, setInstructions] = useState('');
  const action = useAction();
  const token = preview?.preview_id;
  const params = { preview_id: token };

  function dismiss() {
    if (!token) return close();
    action.run('Discarding preview…', async () => {
      await operation('preview.discard', params);
      close();
    });
  }

  function plan(event) {
    event.preventDefault();
    action.run('Preparing import preview…', async () => {
      const result = await upload(file, course?.id);
      setPreview(result);
      setDiff(null);
      if (!course && result.preview_id) {
        setName(file.name.replace(/\.(pdf|pptx)$/i, '').slice(0, 160));
        setInstructions(result.instructions || '');
      }
    });
  }

  function showDiff(path, append = false) {
    action.run('Reading changes…', async () => {
      const result = await operation('preview.diff', { ...params, file: path, offset: append ? diff.next_offset : 0 });
      setDiff({ ...result, path, text: (append ? diff.text : '') + result.text });
    });
  }

  function confirm(event) {
    event.preventDefault();
    action.run(course ? 'Applying import…' : 'Creating course…', async () => {
      const result = course
        ? await operation('upload.confirm', { ...params, course_id: course.id })
        : await operation('course.confirm', { ...params, name, instructions });
      complete(result.course);
    });
  }

  return <Modal title={course ? 'Upload material' : 'New course'} close={dismiss} busy={action.busy}>
    <Failure error={action.error} />
    {action.busy && <Loading>{action.busy}</Loading>}
    {!token && <form onSubmit={plan} className="space-y-4">
      <p className="text-sm text-muted">Choose a lecture to compile into {course ? 'this course’s wiki' : 'a course wiki'}.</p>
      <label className="upload-box">
        <FileUp className="size-6 text-accent" aria-hidden="true" />
        <span className="font-semibold">Lecture file</span>
        <input type="file" accept=".pdf,.pptx" required disabled={!!action.busy}
          onChange={event => { setFile(event.target.files[0]); setPreview(null); action.setError(null); }} />
        <span className="text-xs text-muted">PDF or PowerPoint up to 64 MB</span>
      </label>
      {preview && <Failure error={preview.status === 'duplicate' ? 'This lecture is already in the wiki.' : 'The lecture produced no wiki updates.'} />}
      {!!preview?.warnings?.length && <ul className="list-disc pl-5 text-sm text-muted">{preview.warnings.map((warning, index) => <li key={index}>{warning}</li>)}</ul>}
      {model?.hosted && <p className="text-xs text-muted">Sends lecture excerpts to {model.provider} / {model.model}</p>}
      <Button type="submit" variant="primary" disabled={!file || !!action.busy}><Upload className="size-4" /> Preview import</Button>
    </form>}
    {token && <form onSubmit={confirm} className="space-y-4">
      {!course && <>
        <label>Course name<input value={name} onChange={event => setName(event.target.value)} required maxLength={160} /></label>
        <label>Teaching instructions<textarea rows={5} value={instructions} onChange={event => setInstructions(event.target.value)} required maxLength={2000} /></label>
        {preview.metadata_error && <div className="space-y-2">
          <Failure error={preview.metadata_error} />
          <Button disabled={!!action.busy} onClick={() => action.run('Drafting teaching instructions…', async () => {
            const updated = await operation('course.retry_metadata', params);
            setPreview(updated);
            if (updated.instructions) setInstructions(updated.instructions);
          })}>Retry instruction draft</Button>
        </div>}
      </>}
      <div className="rounded-xl border border-line bg-page p-4">
        <h3 className="flex items-center gap-2 font-semibold"><GitCompareArrows className="size-4 text-accent" /> Wiki changes</h3>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-muted">{preview.changes?.map((change, index) => <li key={index}>{change}</li>)}</ul>
        {!!preview.warnings?.length && <ul className="mt-3 list-disc pl-5 text-sm text-amber-800">{preview.warnings.map((warning, index) => <li key={index}>{warning}</li>)}</ul>}
        <div className="mt-3 flex flex-wrap gap-2">
          {preview.files?.map(path => <Button key={path} variant="ghost" disabled={!!action.busy} onClick={() => showDiff(path)}>{path}</Button>)}
        </div>
        {diff && <div className="mt-3 space-y-2">
          <h4 className="break-all text-sm font-semibold">{diff.path}</h4>
          <pre className="max-h-64 overflow-auto rounded-lg bg-slate-900 p-3 text-xs text-slate-100">{diff.text || 'No textual diff'}</pre>
          {diff.next_offset != null && <Button disabled={!!action.busy} onClick={() => showDiff(diff.path, true)}>Load more changes</Button>}
        </div>}
      </div>
      <div className="flex flex-wrap gap-2">
        <Button type="submit" variant="primary" disabled={!!action.busy}>{course ? 'Apply changes' : 'Create course'}</Button>
        <Button onClick={dismiss} disabled={!!action.busy}>Discard preview</Button>
      </div>
    </form>}
  </Modal>;
}

export function LinkDialog({ close, complete }) {
  const [path, setPath] = useState('');
  const action = useAction();
  return <Modal title="Link existing wiki" close={close} busy={action.busy}>
    <p className="text-sm text-muted">Enter the folder path on this computer. The wiki stays in its current location.</p>
    <Failure error={action.error} />
    <form className="space-y-4" onSubmit={event => {
      event.preventDefault();
      action.run('Linking wiki…', async () => complete((await operation('course.link', { path: path.trim() })).course));
    }}>
      <label>Wiki folder<input required value={path} onChange={event => setPath(event.target.value)} placeholder="/path/to/wiki" /></label>
      <Button type="submit" variant="primary" disabled={!path.trim() || !!action.busy}><Link2 className="size-4" /> Link wiki</Button>
      {action.busy && <Loading>{action.busy}</Loading>}
    </form>
  </Modal>;
}
