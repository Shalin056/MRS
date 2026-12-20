// Finds the main colour of a movie poster. The site uses it to tint itself
// when a visitor picks a movie.
//
// How: load a tiny (92 px wide) copy of the poster, draw it on a hidden
// canvas, and look at its pixels. TMDB's image server allows reading the
// pixels (it sends the header Access-Control-Allow-Origin: *).
import { useEffect, useState } from 'react';

const coloursFound = new Map(); // poster url -> Promise of its colour (so each poster is only read once)

/** The 92-px-wide version of a TMDB poster address (quick to download). */
export function smallPoster(url) {
  return url?.replace(/\/t\/p\/(w\d+|original)\//, '/t/p/w92/');
}

/**
 * The poster's main colour as CSS, like "hsl(32 68% 64%)". Gives null when the
 * poster is missing, fails to load, or is black and white itself (then the
 * site simply stays black and white).
 */
export function posterColour(url) {
  if (!url) return Promise.resolve(null);
  if (!coloursFound.has(url)) {
    coloursFound.set(url, readColour(url));
  }
  return coloursFound.get(url);
}

function readColour(url) {
  return new Promise((resolve) => {
    const image = new Image();
    image.crossOrigin = 'anonymous'; // needed to be allowed to read the pixels
    image.onload = () => {
      try {
        resolve(mainColour(image));
      } catch {
        resolve(null); // the browser refused to let us read the pixels
      }
    };
    image.onerror = () => resolve(null);
    image.src = smallPoster(url);
  });
}

/** Draw the image very small on a canvas and work out its main colour. */
export function mainColour(image, width = 24, height = 36) {
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  const context = canvas.getContext('2d', { willReadFrequently: true });
  if (!context) return null;
  context.drawImage(image, 0, 0, width, height);
  const pixels = context.getImageData(0, 0, width, height).data;
  return colourOfPixels(pixels);
}

/**
 * The hue (0-360 degrees around the colour wheel: 0 red, 120 green, 240 blue)
 * of one pixel, and how colourful it is (0 = grey, 1 = pure colour).
 */
function hueOf(red, green, blue) {
  const brightest = Math.max(red, green, blue);
  const darkest = Math.min(red, green, blue);
  const colourfulness = brightest - darkest;
  if (colourfulness === 0) return { hue: 0, colourfulness: 0, brightest };

  // The standard formula for turning red/green/blue into a hue.
  let hue;
  if (brightest === red) hue = ((green - blue) / colourfulness) % 6;
  else if (brightest === green) hue = (blue - red) / colourfulness + 2;
  else hue = (red - green) / colourfulness + 4;
  hue = (hue * 60 + 360) % 360;
  return { hue, colourfulness, brightest };
}

/**
 * The colour logic on the raw pixel bytes (red, green, blue, alpha, red, ...).
 * Kept separate so tests can call it without a real image.
 *
 * Every pixel votes for its hue. The colour wheel is split into 12 slices of
 * 30 degrees, and a vote counts more the more colourful and bright the pixel
 * is, so greys, blacks and whites count for nothing. The slice with the most
 * votes wins.
 */
export function colourOfPixels(pixels) {
  const slices = Array.from({ length: 12 }, () => ({ votes: 0, x: 0, y: 0, saturation: 0 }));
  let totalVotes = 0;

  for (let i = 0; i < pixels.length; i += 4) {
    const { hue, colourfulness, brightest } = hueOf(pixels[i] / 255, pixels[i + 1] / 255, pixels[i + 2] / 255);
    if (colourfulness < 0.08) continue; // almost grey: no vote
    const vote = colourfulness * brightest;
    const slice = slices[Math.floor(hue / 30) % 12];
    slice.votes += vote;
    // Also add up the hue as a point on a circle, to average the exact hue
    // inside the slice later (an ordinary average fails around 0/360 degrees).
    const angle = (hue * Math.PI) / 180;
    slice.x += Math.cos(angle) * vote;
    slice.y += Math.sin(angle) * vote;
    slice.saturation += (colourfulness / brightest) * vote;
    totalVotes += vote;
  }

  let winner = slices[0];
  for (const slice of slices) {
    if (slice.votes > winner.votes) winner = slice;
  }

  // Too little colour overall: treat it as a black-and-white poster.
  // Dark posters (The Dark Knight) score about 0.014 per pixel; true
  // black-and-white ones (Schindler's List) about 0.0002.
  const pixelCount = pixels.length / 4;
  if (totalVotes < pixelCount * 0.004 || winner.votes === 0) return null;

  const hue = Math.round(((Math.atan2(winner.y, winner.x) * 180) / Math.PI + 360) % 360);
  const averageSaturation = (winner.saturation / winner.votes) * 90;
  const saturation = Math.round(Math.min(80, Math.max(45, averageSaturation))); // keep it between 45% and 80%
  // A fixed lightness (64%) so the colour always reads well on the dark background.
  return `hsl(${hue} ${saturation}% 64%)`;
}

/** React hook: the poster's main colour, or null until (or unless) it is known. */
export function usePosterColour(url) {
  const [colour, setColour] = useState(null);
  useEffect(() => {
    let stillWanted = true; // becomes false if the url changes before the colour is ready
    setColour(null);
    posterColour(url).then((found) => {
      if (stillWanted) setColour(found);
    });
    return () => {
      stillWanted = false;
    };
  }, [url]);
  return colour;
}
