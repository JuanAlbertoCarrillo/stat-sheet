import { useCallback, useState } from "react";

import { DataTable } from "./components/DataTable";
import { ResultSummary } from "./components/ResultSummary";
import { SearchBar } from "./components/SearchBar";
import { SqlViewer } from "./components/SqlViewer";
import { StatusBadge } from "./components/StatusBadge";
import { WarningBanner } from "./components/WarningBanner";
import { useSearchPipeline } from "./hooks/useSearchPipeline";
import { isErrorStatus } from "./types/api";

const EXAMPLE_QUESTIONS = [
  "Total assists by Nikola Jokic in 2023-24",
  "Top 3 Lakers scorers in 2024-25",
  "Compare Embiid vs Giannis rebounds in 2023-24",
] as const;

export default function App() {
  const { loading, result, networkError, search } = useSearchPipeline();
  const [query, setQuery] = useState("");

  const handleSearch = useCallback(
    (value: string) => {
      setQuery(value);
      void search(value);
    },
    [search],
  );

  const showTable =
    result?.status === "success" && result.columns.length > 0 && result.rows.length > 0;
  const showNoResults = result?.status === "no_results";
  const showApiError = result && isErrorStatus(result.status);
  const showSql = result?.status === "success" && result.sql;

  return (
    <div className="app">
      <div className="app__promo" aria-hidden="true">
        <span className="app__promo-text">Regular season box scores · 2022-23 through 2024-25</span>
      </div>

      <header className="app__hero">
        <div className="app__hero-layout">
          <div className="app__hero-logo-wrap">
            <img
              className="app__hero-logo"
              src="/nba-trans.png"
              alt="NBA"
              width={88}
              height={88}
            />
          </div>
          <div className="app__hero-inner">
            <p className="app__eyebrow">Natural language interface</p>
            <h1 className="app__headline">Ask anything about NBA stats</h1>
            <p className="app__subtitle">
              Type a question in plain English. Stat-Sheet turns it into validated, read-only SQL
              against historical regular-season box scores.
            </p>
          </div>
        </div>
      </header>

      <main className="app__main">
        <div className="app__main-inner">
          <section className="app__section app__section--search" aria-labelledby="search-heading">
            <h2 id="search-heading" className="app__section-title">
              Search
            </h2>
            <SearchBar
              query={query}
              onQueryChange={setQuery}
              onSearch={handleSearch}
              loading={loading}
            />

            <div className="app__examples" role="group" aria-label="Example questions">
              <p className="app__examples-label">Try an example</p>
              <div className="app__examples-list">
                {EXAMPLE_QUESTIONS.map((example) => (
                  <button
                    key={example}
                    type="button"
                    className="app__example-btn"
                    onClick={() => handleSearch(example)}
                    disabled={loading}
                  >
                    {example}
                  </button>
                ))}
              </div>
            </div>
          </section>

          {loading && (
            <div className="loading" role="status" aria-live="polite">
              <div className="loading__spinner" aria-hidden="true" />
              <span className="loading__label">Running query...</span>
            </div>
          )}

          {networkError && !loading && (
            <div className="app__error-panel" role="alert">
              <p className="app__error-text">{networkError}</p>
            </div>
          )}

          {result && !loading && (
            <section className="app__section app__section--results" aria-live="polite">
              <div className="app__results-header">
                <h2 className="app__section-title">Results</h2>
                <span className="app__meta">{result.latency_ms} ms</span>
              </div>

              {result.warning && <WarningBanner message={result.warning} />}

              <StatusBadge status={result.status} />

              {showApiError && result.error && (
                <div className="app__error-panel" role="alert">
                  <p className="app__error-text">{result.error}</p>
                </div>
              )}

              {showNoResults && (
                <p className="app__message app__message--info">
                  No rows matched this query. Try adjusting the season, player name, or stat.
                </p>
              )}

              {showTable && result.summary && <ResultSummary summary={result.summary} />}

              {showTable && <DataTable columns={result.columns} rows={result.rows} />}

              {showSql && <SqlViewer sql={result.sql!} />}
            </section>
          )}
        </div>
      </main>

      <footer className="app__footer">
        <p>Stat-Sheet · Portfolio demo · Read-only Postgres + Groq NL→SQL</p>
      </footer>
    </div>
  );
}
