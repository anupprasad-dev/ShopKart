import { Outlet } from "react-router-dom";
import Navbar from "./Navbar";

// Layout for the customer-facing store (top navbar)
export default function StoreLayout() {
  return (
    <>
      <Navbar />
      <main>
        <Outlet />
      </main>
    </>
  );
}
