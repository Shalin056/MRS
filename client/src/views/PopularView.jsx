import { useState } from 'react';
import { api } from '../api/client.js';
import { ResultsSection } from '../components/ResultsSection.jsx';
import { useAsync } from '../hooks/useAsync.js';

/** The highest-rated movies of all time, optionally for one genre. */
export function PopularView({ onShowDetails, onSelectMovie }) {
  const [genre, setGenre] = useState('');
  const genres = useAsync((signal) => api.genres({ signal }), []);

  return (
    <>
      <section className="hero hero--compact">
        <p className="eyebrow">The hall of fame</p>
        <h1 className="hero__title hero__title--small">
          Top <em>rated</em>.
        </h1>
        <p className="lead">The best-loved movies of all time, rated by thousands of movie fans.</p>
        <label className="select">
          <span>Genre</span>
          <select value={genre} onChange={(event) => setGenre(event.target.value)}>
            <option value="">Any genre</option>
            {genres.data?.map((name) => (
              <option key={name} value={name}>{name}</option>
            ))}
          </select>
        </label>
      </section>
      <ResultsSection
        key={genre}
        title={genre ? `Top rated ${genre} movies` : 'Top rated movies'}
        load={(page, signal) => api.popular(genre || undefined, page, { signal })}
        onShowDetails={onShowDetails}
        onFindSimilar={onSelectMovie}
      />
    </>
  );
}
