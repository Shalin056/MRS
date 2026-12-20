import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import App from '../App.jsx';

const movie = (tmdb_id, title) => ({ tmdb_id, title, release_year: 2008, genres: ['Action'], poster_url: null });
const json = (body, status = 200) => Promise.resolve(new Response(JSON.stringify(body), { status }));

const routes = {
  '/api/v1/movies/search': () => json({ query: 'dark', results: [movie(155, 'The Dark Knight')], suggestions: [] }),
  '/api/v1/recommendations/content/155': () =>
    json({
      strategy: 'content',
      results: [movie(272, 'Batman Begins'), movie(49026, 'The Dark Knight Rises')],
      pagination: { page: 1, page_size: 10, total: 2, has_next: false },
    }),
  '/api/v1/recommendations/collaborative/155': () =>
    json({ error: { code: 'NOT_ENOUGH_RATINGS', message: 'Not enough ratings.' } }, 404),
};

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn((url) => {
    const path = new URL(url, 'http://localhost').pathname;
    return routes[path] ? routes[path]() : json({ error: { code: 'NOT_FOUND', message: 'nope' } }, 404);
  }));
});
afterEach(() => vi.unstubAllGlobals());

describe('App', () => {
  it('searches for a movie and shows content-based recommendations', async () => {
    const user = userEvent.setup();
    render(<App />);
    await user.type(screen.getByRole('combobox', { name: /movie title/i }), 'dark');
    await user.click(await screen.findByRole('option', { name: /The Dark Knight/ }));

    expect(await screen.findByText('Batman Begins')).toBeInTheDocument();
    expect(screen.getByText(/Because you picked The Dark Knight/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /next page/i })).toBeDisabled();
  });

  it('shows the server error message when a strategy cannot be used', async () => {
    const user = userEvent.setup();
    render(<App />);
    await user.type(screen.getByRole('combobox', { name: /movie title/i }), 'dark');
    await user.click(await screen.findByRole('option', { name: /The Dark Knight/ }));
    await user.click(screen.getByRole('radio', { name: 'Collaborative' }));

    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('Not enough ratings.'));
  });
});
