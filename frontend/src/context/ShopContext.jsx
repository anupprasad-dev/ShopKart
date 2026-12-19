import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import api from "../api/client";
import { useAuth } from "./AuthContext";

const ShopContext = createContext(null);

// Cart and wishlist state for the logged in customer, shared by the navbar, product pages and cart page.
export function ShopProvider({ children }) {
  const { user } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [cart, setCart] = useState(null);
  const [wishIds, setWishIds] = useState(() => new Set());

  const isCustomer = user?.role === "customer";
  // Guests see the buttons too (they are sent to login). Staff, sellers and delivery partners do not shop.
  const canShop = !user || isCustomer;

  useEffect(() => {
    if (!isCustomer) {
      setCart(null);
      setWishIds(new Set());
      return;
    }
    let active = true;
    api.get("/cart/").then((res) => active && setCart(res.data)).catch(() => {});
    api.get("/wishlist/ids/").then((res) => active && setWishIds(new Set(res.data.ids))).catch(() => {});
    return () => {
      active = false;
    };
  }, [isCustomer, user?.id]);

  // Sends a guest to login and brings them back to this page afterwards
  const needLogin = useCallback(() => {
    navigate("/login", { state: { from: location } });
  }, [navigate, location]);

  const refreshCart = useCallback(async () => {
    const { data } = await api.get("/cart/");
    setCart(data);
    return data;
  }, []);

  const addToCart = useCallback(
    async (productId, quantity = 1) => {
      if (!user) return needLogin();
      const { data } = await api.post("/cart/items/", { product_id: productId, quantity });
      setCart(data);
      return data;
    },
    [user, needLogin]
  );

  const setQuantity = useCallback(async (itemId, quantity) => {
    const { data } = await api.patch(`/cart/items/${itemId}/`, { quantity });
    setCart(data);
  }, []);

  const removeItem = useCallback(async (itemId) => {
    const { data } = await api.delete(`/cart/items/${itemId}/`);
    setCart(data);
  }, []);

  const toggleWishlist = useCallback(
    async (productId) => {
      if (!user) return needLogin();
      const saved = wishIds.has(productId);
      // update the heart straight away, then confirm with the server's answer
      setWishIds((prev) => {
        const next = new Set(prev);
        if (saved) next.delete(productId);
        else next.add(productId);
        return next;
      });
      try {
        const { data } = saved
          ? await api.delete(`/wishlist/${productId}/`)
          : await api.post("/wishlist/", { product_id: productId });
        setWishIds(new Set(data.ids));
      } catch (err) {
        setWishIds((prev) => {
          const next = new Set(prev);
          if (saved) next.add(productId);
          else next.delete(productId);
          return next;
        });
        throw err;
      }
    },
    [user, wishIds, needLogin]
  );

  const value = useMemo(
    () => ({
      cart,
      cartCount: cart?.item_count ?? 0,
      wishIds,
      isCustomer,
      canShop,
      refreshCart,
      addToCart,
      setQuantity,
      removeItem,
      toggleWishlist,
    }),
    [cart, wishIds, isCustomer, canShop, refreshCart, addToCart, setQuantity, removeItem, toggleWishlist]
  );
  return <ShopContext.Provider value={value}>{children}</ShopContext.Provider>;
}

export const useShop = () => useContext(ShopContext);
