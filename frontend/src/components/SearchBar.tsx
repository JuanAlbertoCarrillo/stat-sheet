import { FormEvent } from "react";

interface SearchBarProps {
  query: string;
  onQueryChange: (query: string) => void;
  onSearch: (query: string) => void;
  loading: boolean;
}

export function SearchBar({ query, onQueryChange, onSearch, loading }: SearchBarProps) {
  const trimmed = query.trim();
  const isEmpty = trimmed.length === 0;

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (isEmpty || loading) {
      return;
    }
    onSearch(trimmed);
  }

  return (
    <div className="search-bar">
      <form className="search-bar__form" onSubmit={handleSubmit} noValidate>
        <label htmlFor="query-input" className="visually-hidden">
          Natural language query
        </label>
        <input
          id="query-input"
          className="search-bar__input"
          type="text"
          value={query}
          onChange={(event) => onQueryChange(event.target.value)}
          placeholder="Ask about NBA stats in plain English"
          disabled={loading}
          maxLength={500}
          autoComplete="off"
          spellCheck
        />
        <button
          className="search-bar__submit"
          type="submit"
          disabled={loading || isEmpty}
          aria-disabled={loading || isEmpty}
        >
          {loading ? "Running..." : "Search"}
        </button>
      </form>
    </div>
  );
}
