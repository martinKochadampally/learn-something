import { Check } from 'lucide-react';

export function Completed() {
  return <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-800">
    <Check className="size-4" aria-hidden="true" /> Completed
  </span>;
}
