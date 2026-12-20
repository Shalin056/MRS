// The main colour of a poster, used to tint the site when a visitor picks a
// movie. It is read from a tiny (92 px) copy of the poster drawn on a canvas;
// TMDB's image server allows this (it sends Access-Control-Allow-Origin: *).
import { useEffect, useState } from 'react';

const cache = new Map(); // poster url -> Promise<string | null>

/** The 92-px-wide version of a TMDB poster url (fast to download). */
export const smallPoster = (url) => url?.replace(/\/t\/p\/(w\d+|original)\//, '/t/p/w92/');

/**
 * Resolve to a CSS colour such as "hsl(32 68% 64%)", or null when the poster
 * is missing, fails to load, or is itself black and white (then the site
 * simply stays in black and white).
 */
export function posterColour(url) {
  if (!url) return Promise.resolve(null);
  if (!cache.has(url)) {
    cache.set(
      url,
      new Promise((resolve) => {
        const img = new Image();
        img.crossOrigin = 'anonymous';
        img.onload = () => {
          try {
            resolve(mainColour(img));
          } catch {
            resolve(null); // canvas unavailable or blocked
          }
        };
        img.onerror = () => resolve(null);
        img.src = smallPoster(url);
      }),
    );
  }
  return cache.get(url);
}

/**
 * Most prominent hue of an image: every pixel votes for its hue (12 bins of
 * 30 degrees), weighted by how colourful and bright it is, so greys, blacks
 * and whites count for nothing. The winning hue gets a fixed lightness so it
 * always reads well on the dark background.
 */
export function mainColour(img, w = 24, h = 36) {
  const canvas = document.createElement('canvas');
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext('2d', { willReadFrequently: true });
  if (!ctx) return null;
  ctx.drawImage(img, 0, 0, w, h);
  return colourOfPixels(ctx.getImageData(0, 0, w, h).data);
}

/** The colour logic on raw RGBA bytes (separate so tests can call it). */
export function colourOfPixels(data) {
  const bins = Array.from({ length: 12 }, () => ({ weight: 0, x: 0, y: 0, sat: 0 }));
  let total = 0;
  for (let i = 0; i < data.length; i += 4) {
    const r = data[i] / 255;
    const g = data[i + 1] / 255;
    const b = data[i + 2] / 255;
    const max = Math.max(r, g, b);
    const min = Math.min(r, g, b);
    const chroma = max - min;
    if (chroma < 0.08) continue; // grey-ish
    let hue;
    if (max === r) hue = ((g - b) / chroma) % 6;
    else if (max === g) hue = (b - r) / chroma + 2;
    else hue = (r - g) / chroma + 4;
    hue = (hue * 60 + 360) % 360;
    const weight = chroma * max;
    const bin = bins[Math.floor(hue / 30) % 12];
    bin.weight += weight;
    bin.x += Math.cos((hue * Math.PI) / 180) * weight;
    bin.y += Math.sin((hue * Math.PI) / 180) * weight;
    bin.sat += (chroma / max) * weight;
    total += weight;
  }
  const best = bins.reduce((a, b) => (b.weight > a.weight ? b : a));
  // Dark posters (The Dark Knight) score ~0.014 per pixel; true black-and-white
  // ones (Schindler's List) ~0.0002. Below 0.004 the site stays grey.
  if (total < (data.length / 4) * 0.004 || best.weight === 0) return null;
  const hue = Math.round(((Math.atan2(best.y, best.x) * 180) / Math.PI + 360) % 360);
  const sat = Math.round(Math.min(80, Math.max(45, (best.sat / best.weight) * 90)));
  return `hsl(${hue} ${sat}% 64%)`;
}

/** React hook: the poster's main colour, or null until (or unless) known. */
export function usePosterColour(url) {
  const [colour, setColour] = useState(null);
  useEffect(() => {
    let live = true;
    setColour(null);
    posterColour(url).then((c) => live && setColour(c));
    return () => {
      live = false;
    };
  }, [url]);
  return colour;
}
