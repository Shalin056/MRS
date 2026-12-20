import { useEffect, useState } from 'react';

/**
 * Load data, e.g. `useAsync((signal) => api.popular(genre, page, { signal }), [genre, page])`.
 * Runs `fn(signal)` whenever `deps` change, and returns { data, error, loading }.
 *
 * - The previous request is aborted when deps change, so a slow old response
 *   can never overwrite a newer one.
 * - `loading` is true from the very first render after deps change. (React
 *   runs effects after rendering, so without the `key` check there would be
 *   one render where the old "nothing found" state shows for the new input.)
 * - While new data loads, the previous `data` is kept, so lists don't flash.
 * - Pass `enabled = false` to skip (data becomes null).
 *
 * `deps` must be plain values (numbers, strings, arrays of them).
 */
export function useAsync(fn, deps, enabled = true) {
  const key = JSON.stringify([...deps, enabled]); // one text that changes whenever the inputs change
  const [state, setState] = useState({ key: null, data: null, error: null, loading: false });

  useEffect(() => {
    if (!enabled) {
      setState({ key, data: null, error: null, loading: false });
      return undefined;
    }
    const controller = new AbortController();
    setState((previous) => ({ ...previous, key, error: null, loading: true }));
    fn(controller.signal)
      .then((data) => setState({ key, data, error: null, loading: false }))
      .catch((error) => {
        if (error.name !== 'AbortError') setState({ key, data: null, error, loading: false });
      });
    return () => controller.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  const fresh = state.key === key; // false until the effect above has run for the new inputs
  return {
    data: enabled ? state.data : null,
    error: fresh ? state.error : null,
    loading: enabled && (!fresh || state.loading),
  };
}
