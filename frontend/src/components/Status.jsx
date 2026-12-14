import { AlertCircle, BookOpen, LoaderCircle } from 'lucide-react';

export function Button({ variant = 'secondary', className = '', children, ...props }) {
  return <button type="button" className={`button button-${variant} ${className}`} {...props}>{children}</button>;
}

export function Loading({ children = 'Loading…' }) {
  return <p className="flex items-center gap-2 text-sm text-muted" role="status"><LoaderCircle className="size-4 animate-spin" />{children}</p>;
}

export function Failure({ error, retry }) {
  if (!error) return null;
  return <div className="flex flex-wrap items-center gap-2 rounded-xl bg-rose-50 p-3 text-sm text-rose-800" role="alert">
    <AlertCircle aria-hidden="true" className="size-4 shrink-0" />
    <span className="flex-1">{error.message || error}</span>
    {retry && <Button onClick={retry}>Try again</Button>}
  </div>;
}

export function Pending({ state, children }) {
  if (state.error) return <Failure error={state.error} retry={state.reload} />;
  if (!state.data) return <Loading />;
  return children(state.data);
}

export function Empty({ icon: Icon = BookOpen, title, children, action }) {
  return <div className="surface flex min-h-56 flex-col items-center justify-center gap-3 px-5 py-9 text-center">
    <span className="icon-tile"><Icon className="size-5" aria-hidden="true" /></span>
    <div>
      <h3 className="font-semibold">{title}</h3>
      {children && <p className="mt-1 max-w-md text-sm leading-6 text-muted">{children}</p>}
    </div>
    {action}
  </div>;
}

export function Heading({ title, description, children }) {
  return <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
    <div><h1 className="text-3xl font-bold tracking-tight sm:text-4xl">{title}</h1>
      {description && <p className="mt-2 text-sm leading-6 text-muted">{description}</p>}
    </div>
    {children && <div className="flex flex-wrap gap-2">{children}</div>}
  </div>;
}
