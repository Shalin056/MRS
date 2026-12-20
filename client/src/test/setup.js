import '@testing-library/jest-dom/vitest';
import { cleanup } from '@testing-library/react';
import { afterEach } from 'vitest';

// Unmount rendered components between tests, and start every test at the home page address.
afterEach(() => {
  cleanup();
  window.history.replaceState(null, '', '/');
});

// jsdom doesn't implement scrolling; the app calls it after picking a movie.
window.scrollTo = () => {};

// jsdom has no <dialog> support yet; give it the two methods the app uses.
if (typeof HTMLDialogElement !== 'undefined' && !HTMLDialogElement.prototype.showModal) {
  HTMLDialogElement.prototype.showModal = function showModal() {
    this.open = true;
  };
  HTMLDialogElement.prototype.close = function close() {
    this.open = false;
    this.dispatchEvent(new Event('close'));
  };
}
