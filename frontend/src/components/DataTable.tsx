interface DataTableProps {
  columns: string[];
  rows: (string | number | boolean | null)[][];
}

function formatCell(value: string | number | boolean | null): string {
  if (value === null || value === undefined) {
    return "—";
  }
  if (typeof value === "number") {
    return Number.isInteger(value) ? String(value) : value.toFixed(2);
  }
  return String(value);
}

export function DataTable({ columns, rows }: DataTableProps) {
  if (columns.length === 0) {
    return null;
  }

  return (
    <div className="data-table-wrap">
      <div className="data-table-scroll">
        <table className="data-table">
          <thead>
            <tr>
              {columns.map((column) => (
                <th key={column} scope="col">
                  {column}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, rowIndex) => (
              <tr key={`row-${rowIndex}`}>
                {columns.map((column, colIndex) => (
                  <td key={`${column}-${colIndex}`}>{formatCell(row[colIndex] ?? null)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="data-table__count" aria-live="polite">
        {rows.length} {rows.length === 1 ? "row" : "rows"}
      </div>
    </div>
  );
}
