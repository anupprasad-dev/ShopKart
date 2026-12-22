import { Link } from "react-router-dom";
import { formatPrice } from "../utils/format";

// The product lines of one shipment. Names and prices are the ones saved at purchase time.
export default function OrderItems({ items, linkable = false, reviewable = false }) {
  return (
    <ul className="divide-y">
      {items.map((item) => (
        <li key={item.id} className="flex items-center gap-3 py-2">
          <div className="h-14 w-14 shrink-0 overflow-hidden rounded bg-gray-100">
            {item.image && <img src={item.image} alt="" className="h-full w-full object-cover" />}
          </div>
          <div className="min-w-0 flex-1 text-sm">
            {linkable && item.product_slug ? (
              <Link to={`/products/${item.product_slug}`} className="line-clamp-2 font-medium hover:text-brand">
                {item.product_name}
              </Link>
            ) : (
              <p className="line-clamp-2 font-medium">{item.product_name}</p>
            )}
            <p className="text-gray-500">{formatPrice(item.price)} &times; {item.quantity}</p>
            {reviewable && item.product_slug && (
              <Link to={`/products/${item.product_slug}#reviews`} className="font-medium text-brand">Rate and review</Link>
            )}
          </div>
          <p className="shrink-0 text-sm font-semibold">{formatPrice(item.line_total)}</p>
        </li>
      ))}
    </ul>
  );
}
