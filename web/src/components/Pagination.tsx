import styles from "./Pagination.module.css";

interface Props {
  page: number;
  pageCount: number;
  onChange: (page: number) => void;
}

/** Three pages around the current one, then an ellipsis while more follow: "1 2 3 …". */
function visiblePages(page: number, pageCount: number): (number | "gap")[] {
  const first = Math.max(1, Math.min(page - 1, pageCount - 2));
  const pages: (number | "gap")[] = [first, first + 1, first + 2].filter((n) => n <= pageCount);
  if (first + 2 < pageCount) pages.push("gap");
  return pages;
}

export function Pagination({ page, pageCount, onChange }: Props) {
  if (pageCount <= 1) return null;
  return (
    <nav className={styles.pagination} aria-label="Pages">
      <button type="button" disabled={page === 1} onClick={() => onChange(page - 1)}>
        Previous
      </button>
      {visiblePages(page, pageCount).map((item, index) =>
        item === "gap" ? (
          <span key={`gap-${index}`}>…</span>
        ) : (
          <button type="button" key={item} aria-current={item === page ? "page" : undefined} onClick={() => onChange(item)}>
            {item}
          </button>
        ),
      )}
      <button type="button" disabled={page === pageCount} onClick={() => onChange(page + 1)}>
        Next
      </button>
    </nav>
  );
}
