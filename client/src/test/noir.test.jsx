// The noir theme: posters' main colours and the memoir's colour level.
// Ids (N1, N2, ...) refer to the edge-case appendix in README.md.
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import App from '../App.jsx';
import { colourOfPixels, smallPoster } from '../lib/posterColour.js';

// RGBA bytes for `n` pixels of one colour.
const pixels = (n, [r, g, b]) => Uint8ClampedArray.from({ length: n * 4 }, (_, i) => [r, g, b, 255][i % 4]);
const join = (...parts) => Uint8ClampedArray.from(parts.flatMap((p) => [...p]));
const hueOf = (colour) => Number(colour.match(/^hsl\((\d+)/)[1]);

describe('N1-N3 the main colour of a poster', () => {
  it('N1 a black-and-white poster has no colour, so the site stays grey', () => {
    expect(colourOfPixels(join(pixels(500, [0, 0, 0]), pixels(300, [128, 128, 128]), pixels(64, [250, 250, 250])))).toBeNull();
  });
  it('N2 the most prominent hue wins, at a lightness that reads on black', () => {
    const colour = colourOfPixels(join(pixels(600, [10, 10, 10]), pixels(200, [220, 120, 30]), pixels(64, [30, 60, 200])));
    expect(hueOf(colour)).toBeGreaterThanOrEqual(20);
    expect(hueOf(colour)).toBeLessThanOrEqual(35); // orange, not the smaller blue patch
    expect(colour).toMatch(/ 64%\)$/);
  });
  it('N3 the colour is read from the small 92-px poster', () => {
    expect(smallPoster('https://image.tmdb.org/t/p/w500/abc.jpg')).toBe('https://image.tmdb.org/t/p/w92/abc.jpg');
    expect(smallPoster(undefined)).toBeUndefined();
  });
});

const movie = (tmdb_id, title) => ({ tmdb_id, title, release_year: 2001, genres: ['Drama'], vote_average: 8, poster_url: null });
const json = (body) => Promise.resolve(new Response(JSON.stringify(body), { status: 200 }));
const page = (results) => json({ results, pagination: { page: 1, page_size: 10, total: results.length, has_next: false } });

describe('N4-N6 the memoir brings colour back', () => {
  beforeEach(() => {
    localStorage.clear();
    document.documentElement.style.removeProperty('--memoir');
    vi.stubGlobal('fetch', vi.fn((url) => {
      const path = new URL(url, 'http://localhost').pathname;
      if (path === '/api/v1/recommendations/popular') return page([movie(129, 'Spirited Away'), movie(278, 'The Shawshank Redemption')]);
      if (path === '/api/v1/recommendations/for-movies') return page([movie(4935, "Howl's Moving Castle")]);
      return json([]);
    }));
  });
  afterEach(() => vi.unstubAllGlobals());

  it('N4 with an empty memoir the site is black and white', async () => {
    render(<App />);
    await screen.findByText('Spirited Away');
    expect(document.documentElement.style.getPropertyValue('--memoir')).toBe('0');
    expect(screen.getByText('Spirited Away').closest('li')).not.toHaveClass('is-vivid');
  });

  it('N5 the heart adds a movie to the memoir: its card turns to colour and the site gains colour', async () => {
    const user = userEvent.setup();
    render(<App />);
    await screen.findByText('Spirited Away');
    await user.click(screen.getByRole('button', { name: 'Add Spirited Away to your memoir' }));

    expect(screen.getByText('Spirited Away').closest('li')).toHaveClass('is-vivid');
    expect(screen.getByRole('button', { name: 'Remove Spirited Away from your memoir' })).toBeInTheDocument();
    await waitFor(() => expect(document.documentElement.style.getPropertyValue('--memoir')).toBe('0.2')); // 1 of 5
    expect(JSON.parse(localStorage.getItem('mrs:favourites'))).toEqual([{ tmdb_id: 129, title: 'Spirited Away', release_year: 2001 }]);
  });

  it('N6 five movies restore full colour; the meter says how many are left before that', async () => {
    localStorage.setItem('mrs:favourites', JSON.stringify([1, 2, 3, 4].map((id) => ({ tmdb_id: id, title: `M${id}` }))));
    const user = userEvent.setup();
    render(<App />);
    await user.click(screen.getByRole('tab', { name: 'My memoir' }));
    expect(screen.getByText('1 more movie until full colour.')).toBeInTheDocument();
    await waitFor(() => expect(document.documentElement.style.getPropertyValue('--memoir')).toBe('0.8'));

    await user.click(screen.getByRole('tab', { name: 'Discover' }));
    await user.click(await screen.findByRole('button', { name: 'Add Spirited Away to your memoir' }));
    await waitFor(() => expect(document.documentElement.style.getPropertyValue('--memoir')).toBe('1'));
  });
});
