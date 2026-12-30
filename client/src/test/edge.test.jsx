// Edge cases of the website. Ids in test names (C1, C2, ...) refer to
// the edge-case appendix in README.md.
import { act, render, renderHook, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import App from '../App.jsx';
import { useAsync } from '../hooks/useAsync.js';
import { loadSaved } from '../memoir/MemoirContext.jsx';

const movie = (tmdb_id, title, extra = {}) => ({ tmdb_id, title, release_year: 2008, genres: ['Drama'], vote_average: 7.5, poster_url: null, ...extra });
const json = (body, status = 200) => Promise.resolve(new Response(JSON.stringify(body), { status }));
const page = (results, has_next = false) => json({ results, pagination: { page: 1, page_size: 10, total: results.length, has_next } });
const error = (code, status) => json({ error: { code, message: `technical detail for ${code}` } }, status);

let routes;
function serve(overrides) {
  routes = {
    '/api/v1/recommendations/popular': () => page([movie(278, 'The Shawshank Redemption')]),
    '/api/v1/genres': () => json(['Drama']),
    ...overrides,
  };
}
beforeEach(() => {
  localStorage.clear();
  serve({});
  vi.stubGlobal('fetch', vi.fn((url) => {
    const path = new URL(url, 'http://localhost').pathname;
    return routes[path] ? routes[path](url) : error('NOT_FOUND', 404);
  }));
});
afterEach(() => vi.unstubAllGlobals());

const openFavourites = async (user) => user.click(screen.getByRole('tab', { name: 'My memoir' }));

describe('C1-C3 problems reaching the server are explained in plain words', () => {
  it('C1 offline', async () => {
    serve({ '/api/v1/recommendations/popular': () => Promise.reject(new TypeError('Failed to fetch')) });
    render(<App />);
    expect(await screen.findByRole('alert')).toHaveTextContent(/can't reach the server/i);
  });
  it('C2 server error, with no technical detail shown', async () => {
    serve({ '/api/v1/recommendations/popular': () => error('INTERNAL_ERROR', 500) });
    render(<App />);
    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent(/went wrong on our side/i);
    expect(alert).not.toHaveTextContent(/technical detail|INTERNAL_ERROR/);
  });
  it('C3 too many requests', async () => {
    serve({ '/api/v1/recommendations/popular': () => error('RATE_LIMITED', 429) });
    render(<App />);
    expect(await screen.findByRole('alert')).toHaveTextContent(/little fast/i);
  });
  it('C3b a reply that is not JSON at all', async () => {
    serve({ '/api/v1/recommendations/popular': () => Promise.resolve(new Response('<html>502 Bad Gateway</html>', { status: 502 })) });
    render(<App />);
    expect(await screen.findByRole('alert')).toHaveTextContent(/Something went wrong/i);
  });
});

describe('C4-C9 favourites ("Picks for you")', () => {
  it('C4 ignores a corrupted saved list', () => {
    const store = (value) => ({ getItem: () => value });
    expect(loadSaved(store('not json'))).toEqual([]);
    expect(loadSaved(store('{"a":1}'))).toEqual([]);
    expect(loadSaved(store(null))).toEqual([]);
    const messy = [
      { tmdb_id: 1, title: 'Good' }, { tmdb_id: 1, title: 'Duplicate' }, { tmdb_id: '2', title: 'Id as text' },
      { tmdb_id: -3, title: 'Negative' }, { tmdb_id: 4 }, { tmdb_id: 5, title: '  ' }, null, 'junk',
      ...Array.from({ length: 12 }, (_, i) => ({ tmdb_id: 100 + i, title: `M${i}` })),
    ];
    const kept = loadSaved(store(JSON.stringify(messy)));
    expect(kept[0]).toEqual({ tmdb_id: 1, title: 'Good' });
    expect(kept).toHaveLength(10);
    expect(new Set(kept.map((m) => m.tmdb_id)).size).toBe(10);
  });

  it('C5 adding the same movie twice says so instead of duplicating it', async () => {
    serve({
      '/api/v1/movies/search': () => json({ query: 'toy', results: [movie(862, 'Toy Story')], suggestions: [] }),
      '/api/v1/recommendations/for-movies': () => page([movie(863, 'Toy Story 2')]),
    });
    const user = userEvent.setup();
    render(<App />);
    await openFavourites(user);
    for (let i = 0; i < 2; i += 1) {
      await user.type(screen.getByRole('combobox', { name: /add a movie/i }), 'toy');
      await user.click(await screen.findByRole('option', { name: /Toy Story/ }, { timeout: 3000 }));
    }
    expect(within(screen.getByRole('list', { name: 'Your memoir' })).getAllByRole('listitem')).toHaveLength(1);
    expect(screen.getByText('Toy Story is already in your memoir.')).toBeInTheDocument();
  });

  it('C6 movies that no longer exist are removed, with a note', async () => {
    localStorage.setItem('mrs:favourites', JSON.stringify([{ tmdb_id: 862, title: 'Toy Story' }, { tmdb_id: 999, title: 'Gone Movie' }]));
    serve({
      '/api/v1/recommendations/for-movies': () =>
        json({ ignored_ids: [999], results: [movie(863, 'Toy Story 2')], pagination: { page: 1, page_size: 10, total: 1, has_next: false } }),
    });
    const user = userEvent.setup();
    render(<App />);
    await openFavourites(user);
    expect(await screen.findByText(/Gone Movie is no longer available/)).toBeInTheDocument();
    await waitFor(() => expect(within(screen.getByRole('list', { name: 'Your memoir' })).getAllByRole('listitem')).toHaveLength(1));
    expect(JSON.parse(localStorage.getItem('mrs:favourites'))).toEqual([{ tmdb_id: 862, title: 'Toy Story' }]);
  });

  it('C7 if none of the saved movies exist any more, offers a fresh start', async () => {
    localStorage.setItem('mrs:favourites', JSON.stringify([{ tmdb_id: 999, title: 'Gone Movie' }]));
    serve({ '/api/v1/recommendations/for-movies': () => error('MOVIE_NOT_FOUND', 404) });
    const user = userEvent.setup();
    render(<App />);
    await openFavourites(user);
    await user.click(await screen.findByRole('button', { name: 'Start a new list' }));
    expect(screen.queryByRole('list', { name: 'Your memoir' })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'See an example' })).toBeInTheDocument();
  });

  it('C8 at ten movies the search box is replaced by a hint', async () => {
    localStorage.setItem('mrs:favourites', JSON.stringify(Array.from({ length: 10 }, (_, i) => ({ tmdb_id: i + 1, title: `M${i}` }))));
    serve({ '/api/v1/recommendations/for-movies': () => page([movie(50, 'X')]) });
    const user = userEvent.setup();
    render(<App />);
    await openFavourites(user);
    expect(screen.getByText(/maximum of 10 movies/)).toBeInTheDocument();
    expect(screen.queryByRole('combobox')).not.toBeInTheDocument();
  });

  it('C9 still works when the browser refuses to save (private mode)', async () => {
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('QuotaExceededError'); });
    serve({ '/api/v1/recommendations/for-movies': () => page([movie(863, 'Toy Story 2')]) });
    const user = userEvent.setup();
    render(<App />);
    await openFavourites(user);
    await user.click(screen.getByRole('button', { name: 'See an example' }));
    expect(await screen.findByText('Toy Story 2')).toBeInTheDocument();
    vi.restoreAllMocks();
  });
});

describe('C10-C13 search', () => {
  it('C10 a typo offers clickable suggestions', async () => {
    serve({
      '/api/v1/movies/search': (url) =>
        new URL(url, 'http://x').searchParams.get('q') === 'Interstellar'
          ? json({ query: 'Interstellar', results: [movie(157336, 'Interstellar')], suggestions: [] })
          : json({ query: 'intrstellar', results: [], suggestions: ['Interstellar'] }),
    });
    const user = userEvent.setup();
    render(<App />);
    await user.type(screen.getByRole('combobox'), 'intrstellar');
    expect(await screen.findByText(/couldn't find "intrstellar"/)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Interstellar' }));
    expect(await screen.findByRole('option', { name: /Interstellar/ })).toBeInTheDocument();
  });
  it('C11 the box stops at 100 characters', () => {
    render(<App />);
    expect(screen.getByRole('combobox')).toHaveAttribute('maxLength', '100');
  });
  it('C12 pressing Enter with nothing typed does nothing harmful', async () => {
    const user = userEvent.setup();
    render(<App />);
    await user.click(screen.getByRole('button', { name: 'Find movies' }));
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    expect(fetch).not.toHaveBeenCalledWith(expect.stringContaining('/movies/search'), expect.anything());
  });
  it('C13 a slow old answer never replaces a newer one', async () => {
    const resolvers = {};
    const slow = (key, signal) => new Promise((resolve, reject) => {
      resolvers[key] = resolve;
      signal.addEventListener('abort', () => reject(Object.assign(new Error('aborted'), { name: 'AbortError' })));
    });
    const { result, rerender } = renderHook(({ q }) => useAsync((signal) => slow(q, signal), [q]), { initialProps: { q: 'old' } });
    rerender({ q: 'new' });
    await act(async () => { resolvers.new('NEW'); resolvers.old('OLD'); });
    expect(result.current.data).toBe('NEW');
  });
});

describe('C14-C17 display', () => {
  it('C14 missing poster, rating and year are left out cleanly', async () => {
    serve({ '/api/v1/recommendations/popular': () => page([movie(1, 'Mystery Film', { release_year: null, vote_average: 0, poster_url: null })]) });
    render(<App />);
    const card = (await screen.findByText('Mystery Film')).closest('li');
    expect(card.querySelector('.poster--empty')).toHaveAttribute('data-title', 'Mystery Film');
    expect(card).not.toHaveTextContent('★');
    expect(card).not.toHaveTextContent('()');
  });
  it('C15 an empty list says so', async () => {
    serve({ '/api/v1/recommendations/popular': () => page([]) });
    render(<App />);
    expect(await screen.findByText('No movies found.')).toBeInTheDocument();
  });
  it('C16 paging buttons are disabled at the ends', async () => {
    serve({ '/api/v1/recommendations/popular': () => page([movie(1, 'A')], true) });
    render(<App />);
    expect(await screen.findByRole('button', { name: /Previous/ })).toBeDisabled();
    expect(screen.getByRole('button', { name: /Show more/ })).toBeEnabled();
  });
  it('C17 details that fail to load show a message and can still be closed', async () => {
    serve({ '/api/v1/movies/278': () => error('MOVIE_NOT_FOUND', 404) });
    const user = userEvent.setup();
    render(<App />);
    await user.click(await screen.findByRole('button', { name: 'Details' }));
    expect(await screen.findByRole('alert')).toHaveTextContent("We couldn't find that movie.");
    await user.click(screen.getByRole('button', { name: 'Close' }));
    await waitFor(() => expect(document.querySelector('dialog.details')).toBeNull());
  });
});

describe('C18 keyboard', () => {
  it('arrow keys move between tabs, Home/End jump to the ends', async () => {
    const user = userEvent.setup();
    render(<App />);
    const first = screen.getByRole('tab', { name: 'Discover' });
    first.focus();
    await user.keyboard('{ArrowRight}');
    expect(screen.getByRole('tab', { name: 'My memoir' })).toHaveAttribute('aria-selected', 'true');
    await user.keyboard('{End}');
    expect(screen.getByRole('tab', { name: 'Top rated' })).toHaveAttribute('aria-selected', 'true');
    await user.keyboard('{ArrowRight}'); // wraps around
    expect(screen.getByRole('tab', { name: 'Discover' })).toHaveAttribute('aria-selected', 'true');
  });
  it('only the selected tab is in the Tab order', () => {
    render(<App />);
    const tabs = screen.getAllByRole('tab');
    expect(tabs.map((t) => t.tabIndex)).toEqual([0, -1, -1]);
  });
  it('Escape closes the search suggestions', async () => {
    serve({ '/api/v1/movies/search': () => json({ query: 'up', results: [movie(14160, 'Up')], suggestions: [] }) });
    const user = userEvent.setup();
    render(<App />);
    await user.type(screen.getByRole('combobox'), 'up');
    expect(await screen.findByRole('option', { name: /Up/ })).toBeInTheDocument();
    await user.keyboard('{ArrowDown}{Escape}');
    expect(screen.queryByRole('listbox')).not.toBeInTheDocument();
  });
});
