// Turns a Django REST error response into a readable message
export function getErrorMessage(error) {
  const data = error?.response?.data;
  if (!error?.response) return "Could not connect to the server. Please try again later.";
  if (error.response.status === 429) return "Too many attempts. Please try again after some time.";
  if (error.response.status === 403 && data?.detail) return data.detail;
  if (!data || typeof data === "string") return "Something went wrong. Please try again.";
  if (data.detail) {
    return data.detail === "No active account found with the given credentials"
      ? "Incorrect email or password."
      : data.detail;
  }
  const messages = [];
  for (const [field, value] of Object.entries(data)) {
    const text = Array.isArray(value) ? value.join(" ") : String(value);
    messages.push(field === "non_field_errors" ? text : `${field}: ${text}`);
  }
  return messages.join(" | ") || "Something went wrong. Please try again.";
}
