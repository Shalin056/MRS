// Page addresses: Back, refresh and shared links (lib/address.js and App.jsx).
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { act } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import App from '../App.jsx';
import { addressFor, readAddress } from '../lib/address.js';

const movie = (tmdb_id, title) => ({ tmdb_id, title, release_year: 2008, genres: ['Action'], vote_average: 8, poster_url: null });
const json = (body, status = 200) => Promise.resolve(new Response(JSON.stringify(body), { status }));
const page = (results) => json({ results, pagination: { page: 1, page_size: 10, total: results.length, has_next: false } });

const routes = {
  '/api/v1/movies/155': () => json(movie(155, 'The Dark Knight')),
  '/api/v1/recommendations/hybrid/155': () => page([movie(272, 'Batman Begins')]),
  '/api/v1/recommendations/content/155': () => page([movie(49026, 'The Dark Knight Rises')]),
  '/api/v1/recommendations/popular': () => page([movie(278, 'The Shawshank Redemption')]),
  '/api/v1/genres': () => json(['Action']),
};

beforeEach(() => {
  localStorage.clear();
  vi.stubGlobal('fetch', vi.fn((url) => {
    const path = new URL(url, 'http://localhost').pathname;
    return routes[path] ? routes[path]() : json({ error: { code: 'MOVIE_NOT_FOUND', message: 'nope' } }, 404);
  }));
});
afterEach(() => vi.unstubAllGlobals());

describe('reading and writing addresses', () => {
  it('A1 understands every kind of address', () => {
    expect(readAddress('/')).toEqual({ tab: 'discover', movieId: null, strategy: 'hybrid' });
    expect(readAddress('/memoir').tab).toBe('memoir');
    expect(readAddress('/top-rated').tab).toBe('popular');
    expect(readAddress('/movie/155')).toEqual({ tab: 'discover', movieId: 155, strategy: 'hybrid' });
    expect(readAddress('/movie/155', '?show=fans').strategy).toBe('collaborative');
  });

  it('A2 treats nonsense as the start page', () => {
    expect(readAddress('/movie/abc').movieId).toBe(null);
    expect(readAddress('/movie/155', '?show=nonsense').strategy).toBe('hybrid');
    expect(readAddress('/no/such/page').tab).toBe('discover');
  });

  it('A3 writes back the same addresses it reads', () => {
    for (const address of ['/', '/memoir', '/top-rated', '/movie/155', '/movie/155?show=story']) {
      const [path, search] = address.split('?');
      expect(addressFor(readAddress(path, search ? `?${search}` : ''))).toBe(address);
    }
  });
});

describe('in the website', () => {
  it('A4 a shared link opens the movie with its suggestions', async () => {
    window.history.replaceState(null, '', '/movie/155?show=story');
    render(<App />);
    expect(await screen.findByRole('region', { name: 'Now showing: The Dark Knight' })).toBeInTheDocument();
    expect(await screen.findByText('The Dark Knight Rises')).toBeInTheDocument();
    expect(screen.getByRole('radio', { name: 'Similar story & cast' })).toHaveAttribute('aria-checked', 'true');
  });

  it('A5 tabs change the address, and Back goes back', async () => {
    const user = userEvent.setup();
    render(<App />);
    await user.click(screen.getByRole('tab', { name: 'Top rated' }));
    expect(window.location.pathname).toBe('/top-rated');
    await user.click(screen.getByRole('tab', { name: 'My memoir' }));
    expect(window.location.pathname).toBe('/memoir');

    await act(async () => {
      window.history.back();
      await new Promise((resolve) => window.addEventListener('popstate', resolve, { once: true }));
    });
    expect(screen.getByRole('tab', { name: 'Top rated' })).toHaveAttribute('aria-selected', 'true');
  });

  it('A6 a link to a movie that no longer exists goes back to the start, with a message', async () => {
    window.history.replaceState(null, '', '/movie/999999');
    render(<App />);
    expect(await screen.findByText("We couldn't find that movie.")).toBeInTheDocument();
    expect(window.location.pathname).toBe('/');
  });

  it('A8 if the server is busy, the visitor stays on the shared link (a refresh may work)', async () => {
    routes['/api/v1/movies/42'] = () => json({ error: { code: 'ML_SERVICE_UNAVAILABLE', message: 'busy' } }, 503);
    window.history.replaceState(null, '', '/movie/42');
    render(<App />);
    expect(await screen.findByText(/taking a short break/)).toBeInTheDocument();
    expect(window.location.pathname).toBe('/movie/42');
  });
});
