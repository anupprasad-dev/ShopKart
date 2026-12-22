// Read-only stars. value can be a decimal like 4.3 (the last star is partly filled).
export function Stars({ value = 0, size = "text-base" }) {
  const v = Number(value) || 0;
  return (
    <span className={`inline-flex ${size} leading-none`} role="img" aria-label={`${v.toFixed(1)} out of 5 stars`}>
      {[1, 2, 3, 4, 5].map((n) => {
        const fill = Math.max(0, Math.min(1, v - (n - 1)));
        return (
          <span key={n} className="relative inline-block text-gray-300" aria-hidden="true">
            &#9733;
            <span className="absolute left-0 top-0 overflow-hidden text-yellow-500" style={{ width: `${fill * 100}%` }}>&#9733;</span>
          </span>
        );
      })}
    </span>
  );
}

// Small green badge used on product cards: "4.3 ★ (12)"
export function RatingBadge({ average, count }) {
  if (!count) return null;
  return (
    <span className="inline-flex items-center gap-1 text-xs">
      <span className="rounded bg-green-600 px-1.5 py-0.5 font-semibold text-white">{Number(average).toFixed(1)} &#9733;</span>
      <span className="text-gray-500">({count})</span>
    </span>
  );
}

// Clickable stars for writing a review
export function StarInput({ value, onChange }) {
  return (
    <div className="flex gap-1" role="radiogroup" aria-label="Your rating">
      {[1, 2, 3, 4, 5].map((n) => (
        <button
          key={n}
          type="button"
          role="radio"
          aria-checked={value === n}
          aria-label={`${n} star${n > 1 ? "s" : ""}`}
          onClick={() => onChange(n)}
          className={`text-3xl leading-none ${n <= value ? "text-yellow-500" : "text-gray-300"} hover:text-yellow-400`}
        >
          &#9733;
        </button>
      ))}
    </div>
  );
}
