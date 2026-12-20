import '@testing-library/jest-dom/vitest';
import { cleanup } from '@testing-library/react';
import { afterEach } from 'vitest';

// Unmount rendered components between tests.
afterEach(() => cleanup());

// jsdom doesn't implement scrolling; the app calls it after picking a movie.
window.scrollTo = () => {};
