import { Link } from "react-router-dom";
import { formatPrice } from "../utils/format";
import { RatingBadge } from "./Stars";
import WishlistButton from "./WishlistButton";

export default function ProductCard({ product }) {
  return (
    <Link
      to={`/products/${product.slug}`}
      className="group block overflow-hidden rounded-lg bg-white shadow-sm transition hover:shadow-md"
    >
      <div className="relative aspect-square bg-gray-100">
        <WishlistButton productId={product.id} className="absolute right-2 top-2" />
        {product.image ? (
          <img
            src={product.image}
            alt={product.name}
            loading="lazy"
            className="h-full w-full object-cover"
          />
        ) : (
          <div className="flex h-full items-center justify-center text-sm text-gray-400">No image</div>
        )}
      </div>
      <div className="p-3">
        <h3 className="line-clamp-2 text-sm font-medium group-hover:text-brand">{product.name}</h3>
        {product.brand && <p className="text-xs text-gray-500">{product.brand}</p>}
        <div className="mt-1"><RatingBadge average={product.rating_average} count={product.rating_count} /></div>
        <div className="mt-2 flex flex-wrap items-baseline gap-2">
          <span className="font-semibold">{formatPrice(product.price)}</span>
          {product.discount_percent > 0 && (
            <>
              <span className="text-xs text-gray-400 line-through">{formatPrice(product.mrp)}</span>
              <span className="text-xs font-medium text-green-600">{product.discount_percent}% off</span>
            </>
          )}
        </div>
        {!product.in_stock && <p className="mt-1 text-xs font-medium text-red-600">Out of stock</p>}
      </div>
    </Link>
  );
}
