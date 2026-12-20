import { useEffect, useState } from 'react';

/**
 * Run `fn(signal)` whenever `deps` change and track {data, error, loading}.
 * The previous request is aborted when deps change, so a slow old response
 * can never overwrite a newer one. Pass `enabled = false` to skip.
 */
export function useAsync(fn, deps, enabled = true) {
  const [state, setState] = useState({ data: null, error: null, loading: enabled });

  useEffect(() => {
    if (!enabled) {
      setState({ data: null, error: null, loading: false });
      return undefined;
    }
    const controller = new AbortController();
    setState((s) => ({ ...s, error: null, loading: true }));
    fn(controller.signal)
      .then((data) => setState({ data, error: null, loading: false }))
      .catch((error) => {
        if (error.name !== 'AbortError') setState({ data: null, error, loading: false });
      });
    return () => controller.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, enabled]);

  return state;
}
