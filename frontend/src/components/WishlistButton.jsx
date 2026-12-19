import { useShop } from "../context/ShopContext";

// A heart that saves or removes a product from the wishlist
export default function WishlistButton({ productId, className = "" }) {
  const { canShop, wishIds, toggleWishlist } = useShop();
  if (!canShop) return null;
  const saved = wishIds.has(productId);

  return (
    <button
      type="button"
      aria-label={saved ? "Remove from wishlist" : "Add to wishlist"}
      aria-pressed={saved}
      onClick={(e) => {
        e.preventDefault(); // the card around it is a link
        e.stopPropagation();
        toggleWishlist(productId).catch(() => {});
      }}
      className={`flex h-9 w-9 items-center justify-center rounded-full bg-white/90 shadow transition hover:scale-110 ${className}`}
    >
      <svg viewBox="0 0 24 24" className={`h-5 w-5 ${saved ? "fill-red-500 text-red-500" : "fill-none text-gray-500"}`} stroke="currentColor" strokeWidth="2">
        <path d="M12 21s-7.5-4.6-9.5-9.2C1.2 8.6 3 5 6.5 5c2 0 3.5 1.1 5.5 3.2C14 6.1 15.5 5 17.5 5 21 5 22.8 8.6 21.5 11.8 19.5 16.4 12 21 12 21z" />
      </svg>
    </button>
  );
}
