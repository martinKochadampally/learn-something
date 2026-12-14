import { ArrowLeft } from 'lucide-react';

export function BackButton({ onClick, children }) {
  return <button type="button" onClick={onClick} className="text-link mb-4 inline-flex items-center gap-2 text-sm">
    <ArrowLeft className="size-4" aria-hidden="true" />{children}
  </button>;
}
