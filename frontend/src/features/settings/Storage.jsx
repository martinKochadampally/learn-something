import { useState } from 'react';
import { operation } from '../../api/client';
import { Button, Failure, Heading } from '../../components/Status';
import { useAction } from '../../hooks/operations';

export function StorageSetup({ storage, update }) {
  const [custom, setCustom] = useState(false);
  const [path, setPath] = useState('');
  const action = useAction();
  const select = value => action.run('save', async () => update(await operation('storage.select', { path: value })));
  const retry = () => action.run('retry', async () => update(await operation('storage.retry')));

  return <main className="mx-auto w-full max-w-xl px-5 pt-12 sm:pt-24">
    <p className="mb-4 text-sm font-semibold text-muted">Learn Something</p>
    <Heading title={storage.error ? 'Open your study files' : 'Where should your study files be stored?'} />
    <div className="surface space-y-5 p-5 sm:p-6">
      {storage.error && <Failure error={storage.error} />}
      {storage.error && storage.path && <FolderPath label="Current folder" path={storage.path} />}
      {storage.override ? <>
        <p className="text-sm text-muted">This folder is set by {storage.override}. To choose a different location, update that setting and restart Learn Something.</p>
        <Button disabled={!!action.busy} onClick={retry}>{action.busy === 'retry' ? 'Checking…' : 'Retry folder'}</Button>
      </> : <>
        <FolderPath label="Default folder" path={storage.default_path} />
        <div className="flex flex-wrap gap-2">
          {storage.default_path !== storage.path &&
            <Button variant="primary" disabled={!!action.busy} onClick={() => select('')}>Use default folder</Button>}
          <Button disabled={!!action.busy} aria-expanded={custom} onClick={() => setCustom(value => !value)}>Use another folder</Button>
          {storage.error && <Button disabled={!!action.busy} onClick={retry}>Retry folder</Button>}
        </div>
        {custom && <form className="space-y-3" onSubmit={event => { event.preventDefault(); select(path); }}>
          <label className="block text-sm font-semibold" htmlFor="storage-path">Folder path</label>
          <input autoFocus id="storage-path" className="w-full" value={path} placeholder={storage.default_path}
            onChange={event => setPath(event.target.value)} disabled={!!action.busy} />
          <Button type="submit" variant="primary" disabled={!!action.busy}>Save folder</Button>
        </form>}
      </>}
      {action.busy === 'save' && <p role="status" className="text-sm text-muted">Opening folder…</p>}
      <Failure error={action.error} />
    </div>
  </main>;
}

function FolderPath({ label, path }) {
  return <dl>
    <dt className="text-sm font-semibold">{label}</dt>
    <dd className="mt-1 break-all font-mono text-sm text-muted">{path}</dd>
  </dl>;
}

export function StorageSettings({ storage }) {
  return <>
    <Heading title="Storage" description="This folder holds managed courses, imported originals, and study progress." />
    <section className="surface space-y-3 p-5">
      <FolderPath label="Study files folder" path={storage.path} />
      {storage.override && <p className="text-sm text-muted">Configured by {storage.override}.</p>}
    </section>
  </>;
}
