// Django REST ra error ku sundara text re badalibaku
export function getErrorMessage(error) {
  const data = error?.response?.data;
  if (!error?.response) return "Server sathi connect hela nahi. Pachhe chesta kara.";
  if (error.response.status === 429) return "Bahut chesta hela. Kichhi samay pare pheri chesta kara.";
  if (!data) return "Kichhi gadabad hela.";
  if (typeof data === "string") return "Kichhi gadabad hela.";
  if (data.detail) {
    return data.detail === "No active account found with the given credentials"
      ? "Email na password thik nuhe."
      : data.detail;
  }
  const messages = [];
  for (const [field, value] of Object.entries(data)) {
    const text = Array.isArray(value) ? value.join(" ") : String(value);
    messages.push(field === "non_field_errors" ? text : `${field}: ${text}`);
  }
  return messages.join(" | ") || "Kichhi gadabad hela.";
}
