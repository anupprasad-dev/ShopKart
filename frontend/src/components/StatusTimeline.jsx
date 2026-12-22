import { formatDate } from "../utils/format";

const STEPS = [
  { key: "placed", label: "Placed", at: "created_at" },
  { key: "confirmed", label: "Confirmed", at: "confirmed_at" },
  { key: "packed", label: "Packed", at: "packed_at" },
  { key: "shipped", label: "Shipped", at: "shipped_at" },
  { key: "out_for_delivery", label: "Out for delivery", at: "out_for_delivery_at" },
  { key: "delivered", label: "Delivered", at: "delivered_at" },
];

// Shows how far a shipment has come. A cancelled shipment shows one red line instead.
export default function StatusTimeline({ shipment }) {
  if (shipment.status === "cancelled") {
    return (
      <p className="rounded bg-red-50 px-3 py-2 text-sm text-red-700">
        Cancelled{shipment.cancelled_by_role ? ` by ${shipment.cancelled_by_role}` : ""} on {formatDate(shipment.cancelled_at)}
        {shipment.cancel_reason ? ` - ${shipment.cancel_reason}` : ""}
      </p>
    );
  }
  const current = STEPS.findIndex((s) => s.key === shipment.status);
  return (
    <ol className="flex flex-wrap gap-x-5 gap-y-2 text-xs">
      {STEPS.map((step, i) => {
        const done = i <= current;
        return (
          <li key={step.key} className="flex items-center gap-1.5">
            <span className={`h-3 w-3 rounded-full ${done ? "bg-green-600" : "bg-gray-300"}`} />
            <span className={done ? "font-semibold text-gray-900" : "text-gray-400"}>
              {step.label}
              {done && step.at && shipment[step.at] ? ` (${formatDate(shipment[step.at])})` : ""}
            </span>
          </li>
        );
      })}
    </ol>
  );
}
