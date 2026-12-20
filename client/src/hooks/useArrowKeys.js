/**
 * Keyboard support for a row of options (tabs, or "Show me" choices), as
 * screen-reader users expect: Left/Right (or Up/Down) move to the previous/
 * next option, Home/End jump to the first/last, and focus follows.
 *
 * Use with "roving tabindex": only the selected option has tabIndex 0, so Tab
 * moves past the whole row in one step.
 */
export function arrowKeyHandler(ids, current, select) {
  return (event) => {
    const i = ids.indexOf(current);
    const next = {
      ArrowRight: (i + 1) % ids.length,
      ArrowDown: (i + 1) % ids.length,
      ArrowLeft: (i - 1 + ids.length) % ids.length,
      ArrowUp: (i - 1 + ids.length) % ids.length,
      Home: 0,
      End: ids.length - 1,
    }[event.key];
    if (next === undefined) return;
    event.preventDefault();
    select(ids[next]);
    // Move focus to the newly selected option (it re-renders with the same id).
    const row = event.currentTarget;
    requestAnimationFrame(() => row.querySelector(`[data-id="${ids[next]}"]`)?.focus());
  };
}
