import { useState } from 'react';
import { api } from '../api/client.js';
import { ResultsSection } from '../components/ResultsSection.jsx';
import { useAsync } from '../hooks/useAsync.js';

/** Top-rated movies (weighted MovieLens rating), optionally by genre. */
export function PopularView({ onShowDetails, onSelectMovie }) {
  const [genre, setGenre] = useState('');
  const genres = useAsync((signal) => api.genres({ signal }), []);

  return (
    <>
      <label className="select">
        <span>Genre</span>
        <select value={genre} onChange={(e) => setGenre(e.target.value)}>
          <option value="">All genres</option>
          {genres.data?.map((g) => (
            <option key={g} value={g}>{g}</option>
          ))}
        </select>
      </label>
      <ResultsSection
        key={genre}
        title={genre ? `Most popular ${genre} movies` : 'Most popular movies'}
        load={(page, signal) => api.popular(genre || undefined, page, { signal })}
        onShowDetails={onShowDetails}
        onFindSimilar={onSelectMovie}
      />
    </>
  );
}
