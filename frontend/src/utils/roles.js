// Where each role lands right after logging in
export function homeFor(user) {
  if (!user) return "/";
  if (user.role === "admin" || user.role === "staff") return "/admin";
  if (user.role === "seller") return "/seller/products";
  if (user.role === "delivery") return "/delivery";
  return "/";
}

export const ROLE_LABEL = {
  customer: "Customer",
  seller: "Seller",
  delivery: "Delivery Partner",
  staff: "Staff",
  admin: "Admin",
};
