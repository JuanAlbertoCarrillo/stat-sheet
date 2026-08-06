interface ResultSummaryProps {
  summary: string;
}

export function ResultSummary({ summary }: ResultSummaryProps) {
  return (
    <aside className="result-summary" aria-label="Result summary">
      <p className="result-summary__label">Summary</p>
      <p className="result-summary__text">{summary}</p>
    </aside>
  );
}
