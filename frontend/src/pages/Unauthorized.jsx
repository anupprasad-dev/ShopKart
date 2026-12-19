import { Link } from "react-router-dom";

export default function Unauthorized() {
  return (
    <div className="mt-20 text-center">
      <h1 className="mb-2 text-3xl font-bold">403</h1>
      <p className="mb-4 text-gray-600">You do not have permission to view this page.</p>
      <Link to="/" className="text-brand font-medium">Go to home</Link>
    </div>
  );
}
