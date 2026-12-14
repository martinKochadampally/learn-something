import { useCallback, useEffect, useRef, useState } from 'react';
import { operation } from '../api/client';

export function useOperation(op, params = {}) {
  const key = JSON.stringify(params);
  const [version, setVersion] = useState(0);
  const [state, setState] = useState({});
  const reload = useCallback(() => setVersion(value => value + 1), []);
  useEffect(() => {
    const controller = new AbortController();
    setState({ loading: true });
    operation(op, JSON.parse(key), controller.signal).then(
      data => setState({ data }),
      error => { if (!controller.signal.aborted) setState({ error }); },
    );
    return () => controller.abort();
  }, [op, key, version]);
  return { ...state, reload, setData: data => setState({ data }) };
}

export function useAction() {
  const active = useRef(false);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState(null);
  async function run(label, action) {
    if (active.current) return;
    active.current = true;
    setBusy(label);
    setError(null);
    try {
      await action();
    } catch (failure) {
      setError(failure);
    } finally {
      setBusy('');
      active.current = false;
    }
  }
  return { busy, error, run, setError };
}
