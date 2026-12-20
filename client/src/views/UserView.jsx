import { useState } from 'react';
import { api } from '../api/client.js';
import { MovieGrid } from '../components/MovieCard.jsx';
import { ResultsSection } from '../components/ResultsSection.jsx';
import { ErrorMessage, Loading } from '../components/Status.jsx';
import { useAsync } from '../hooks/useAsync.js';

/** Personalised recommendations for a MovieLens user id. */
export function UserView({ onShowDetails, onSelectMovie }) {
  const [input, setInput] = useState('');
  const [userId, setUserId] = useState(null);
  const samples = useAsync((signal) => api.sampleUsers({ signal }), []);
  const profile = useAsync((signal) => api.user(userId, { signal }), [userId], userId !== null);

  const submit = (e) => {
    e.preventDefault();
    const id = Number.parseInt(input, 10);
    if (id > 0) setUserId(id);
  };

  return (
    <>
      <form className="search" onSubmit={submit}>
        <input
          type="text"
          inputMode="numeric"
          placeholder="Enter your User ID"
          aria-label="User ID"
          value={input}
          onChange={(e) => setInput(e.target.value.replace(/\D/g, ''))}
        />
        <button type="submit" className="btn">Recommend</button>
      </form>

      {samples.data && (
        <p className="hint">
          Try a MovieLens user:{' '}
          {samples.data.map((id) => (
            <button key={id} type="button" className="chip" onClick={() => { setInput(String(id)); setUserId(id); }}>
              {id}
            </button>
          ))}
        </p>
      )}

      {userId !== null && (
        <>
          {profile.loading && <Loading />}
          {profile.data && (
            <section className="results">
              <h2>User {userId} rated {profile.data.ratings_count} movies. Their favourites:</h2>
              <MovieGrid movies={profile.data.favourites.slice(0, 5)} onShowDetails={onShowDetails} onFindSimilar={onSelectMovie} />
            </section>
          )}
          {profile.error && profile.error.code !== 'USER_NOT_FOUND' && <ErrorMessage error={profile.error} />}

          <ResultsSection
            key={userId}
            title={`Recommended for user ${userId}`}
            load={(page, signal) => api.forUser(userId, page, { signal })}
            notice={(data) =>
              data?.fallback === 'popular' && (
                <p className="notice">New user: no rating history yet, so here are the most popular movies.</p>
              )
            }
            onShowDetails={onShowDetails}
            onFindSimilar={onSelectMovie}
          />
        </>
      )}
    </>
  );
}
