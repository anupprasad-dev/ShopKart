const inr = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  minimumFractionDigits: 0,
  maximumFractionDigits: 2,
});

export const formatPrice = (value) => inr.format(Number(value));

export const formatDate = (value) =>
  value
    ? new Date(value).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" })
    : "-";

// Builds a category tree from the flat list returned by the API
export function buildCategoryTree(flat) {
  const roots = flat.filter((c) => c.parent === null);
  return roots.map((root) => ({ ...root, children: flat.filter((c) => c.parent === root.id) }));
}
