import { useEffect, useRef } from 'react';
import { X } from 'lucide-react';
import { Button } from './Status';

export function Modal({ title, children, close, busy }) {
  const ref = useRef(null);
  const heading = useRef(null);
  useEffect(() => {
    const dialog = ref.current;
    dialog.showModal();
    heading.current.focus();
    return () => dialog.close();
  }, []);
  return <dialog ref={ref} className="modal" aria-label={title} onCancel={event => { event.preventDefault(); if (!busy) close(); }}>
    <div className="sticky top-0 z-10 flex items-center justify-between gap-4 border-b border-line bg-white px-5 py-4 sm:px-6">
      <h2 ref={heading} tabIndex={-1} className="text-lg font-bold outline-none">{title}</h2>
      <Button variant="ghost" aria-label="Close dialog" onClick={close} disabled={!!busy}><X className="size-5" /></Button>
    </div>
    <div className="space-y-4 p-5 sm:p-6">{children}</div>
  </dialog>;
}
