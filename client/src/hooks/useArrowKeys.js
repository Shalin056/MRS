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
    const position = ids.indexOf(current);
    const nextPosition = (position + 1) % ids.length; // after the last, back to the first
    const previousPosition = (position - 1 + ids.length) % ids.length; // before the first, the last
    const next = {
      ArrowRight: nextPosition,
      ArrowDown: nextPosition,
      ArrowLeft: previousPosition,
      ArrowUp: previousPosition,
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
