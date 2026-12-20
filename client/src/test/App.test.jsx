import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import App from '../App.jsx';

const movie = (tmdb_id, title) => ({ tmdb_id, title, release_year: 2008, genres: ['Action'], vote_average: 8, poster_url: null });
const json = (body, status = 200) => Promise.resolve(new Response(JSON.stringify(body), { status }));
const page = (results) => json({ results, pagination: { page: 1, page_size: 10, total: results.length, has_next: false } });

const routes = {
  '/api/v1/movies/search': () => json({ query: 'dark', results: [movie(155, 'The Dark Knight')], suggestions: [] }),
  '/api/v1/recommendations/popular': () => page([movie(278, 'The Shawshank Redemption')]),
  '/api/v1/recommendations/hybrid/155': () => page([movie(272, 'Batman Begins'), movie(49026, 'The Dark Knight Rises')]),
  '/api/v1/recommendations/content/155': () => page([movie(272, 'Batman Begins')]),
  '/api/v1/recommendations/collaborative/155': () =>
    json({ error: { code: 'NOT_ENOUGH_RATINGS', message: "'The Dark Knight' does not have enough user ratings for collaborative filtering." } }, 404),
  '/api/v1/recommendations/for-movies': () => page([movie(863, 'Toy Story 2')]),
  '/api/v1/genres': () => json(['Action', 'Animation']),
};

beforeEach(() => {
  localStorage.clear();
  vi.stubGlobal('fetch', vi.fn((url) => {
    const path = new URL(url, 'http://localhost').pathname;
    return routes[path] ? routes[path]() : json({ error: { code: 'NOT_FOUND', message: 'nope' } }, 404);
  }));
});
afterEach(() => vi.unstubAllGlobals());

async function pickDarkKnight(user) {
  await user.type(screen.getByRole('combobox', { name: /movie title/i }), 'dark');
  await user.click(await screen.findByRole('option', { name: /The Dark Knight/ }));
}

describe('App', () => {
  it('shows popular movies to start with, so the page is never empty', async () => {
    render(<App />);
    expect(await screen.findByText('The Shawshank Redemption')).toBeInTheDocument();
    expect(screen.getByText(/Not sure where to start/)).toBeInTheDocument();
  });

  it('recommends "Best picks" for a searched movie by default', async () => {
    const user = userEvent.setup();
    render(<App />);
    await pickDarkKnight(user);

    expect(await screen.findByText('The Dark Knight Rises')).toBeInTheDocument();
    expect(screen.getByText(/If you liked The Dark Knight, try these/)).toBeInTheDocument();
    expect(screen.getByRole('radio', { name: 'Best picks' })).toBeChecked();
  });

  it('explains in plain words when "Fans also liked" has no answer, and offers a way out', async () => {
    const user = userEvent.setup();
    render(<App />);
    await pickDarkKnight(user);
    await user.click(screen.getByRole('radio', { name: 'Fans also liked' }));

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent(/Not enough people have rated this movie/);
    expect(alert).not.toHaveTextContent(/collaborative/i);

    await user.click(screen.getByRole('button', { name: /Show similar story & cast instead/ }));
    expect(screen.getByRole('radio', { name: 'Similar story & cast' })).toBeChecked();
    expect(await screen.findByText('Batman Begins')).toBeInTheDocument();
  });

  it('builds picks from a list of favourite movies', async () => {
    const user = userEvent.setup();
    render(<App />);
    await user.click(screen.getByRole('tab', { name: 'Picks for you' }));
    await user.click(screen.getByRole('button', { name: 'See an example' }));

    const list = screen.getByRole('list', { name: 'Movies you love' });
    expect(within(list).getAllByRole('listitem')).toHaveLength(3);
    expect(await screen.findByText('Toy Story 2')).toBeInTheDocument();
    expect(fetch).toHaveBeenCalledWith(expect.stringContaining('ids=862%2C12%2C9806'), expect.anything());

    await user.click(screen.getByRole('button', { name: 'Remove Finding Nemo' }));
    expect(within(list).getAllByRole('listitem')).toHaveLength(2);
    expect(JSON.parse(localStorage.getItem('mrs:favourites'))).toHaveLength(2);
  });

  it('never shows technical jargon on the page', async () => {
    const user = userEvent.setup();
    render(<App />);
    await screen.findByText('The Shawshank Redemption');
    await pickDarkKnight(user);
    await screen.findByText('The Dark Knight Rises');
    const text = document.querySelector('main').textContent.toLowerCase();
    for (const word of ['content-based', 'collaborative', 'hybrid', 'user id', 'algorithm', 'filtering']) {
      expect(text).not.toContain(word);
    }
  });
});
