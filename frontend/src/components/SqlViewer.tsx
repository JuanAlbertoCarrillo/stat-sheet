import { useState } from "react";

interface SqlViewerProps {
  sql: string;
}

export function SqlViewer({ sql }: SqlViewerProps) {
  const [open, setOpen] = useState(false);

  return (
    <div className="sql-viewer">
      <button
        type="button"
        className="sql-viewer__toggle"
        onClick={() => setOpen((prev) => !prev)}
        aria-expanded={open}
        aria-controls="generated-sql"
      >
        <span>Generated SQL</span>
        <span className="sql-viewer__icon" aria-hidden="true">
          {open ? "−" : "+"}
        </span>
      </button>
      {open && (
        <pre id="generated-sql" className="sql-viewer__pre">
          {sql}
        </pre>
      )}
    </div>
  );
}
