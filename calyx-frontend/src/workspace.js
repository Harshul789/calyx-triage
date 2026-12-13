export const WORKSPACE = "Demo Workspace";
export const SYSTEM = "Collections Ops Console";

export const EXAMPLES = [
  { id: "dashboard", label: "Dashboard totals don’t match", text: "The collection dashboard and payments ledger show different totals for Pune on 10 December 2026. Can you investigate?" },
  { id: "hours", label: "Check calling hours", text: "What is the difference between calling hours for collections calls and customer-requested callbacks?" },
  { id: "reports", label: "Request a ledger export", text: "We need to export the payments ledger for branch reconciliation. Can you help define what the export should include?" },
];

export const money = millis => new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" }).format(millis / 1000);
export const demoTime = timestamp => new Intl.DateTimeFormat("en-IN", {
  timeZone: "Asia/Kolkata", day: "2-digit", month: "short", year: "numeric",
}).format(timestamp);

export function canDecide(approval, actor) {
  return approval?.status === "pending" && (actor === approval.role || actor === "admin");
}

export function canViewInsights(profile) {
  return profile?.role === "Engineer" || profile?.role === "Admin";
}

export function hasCaseFile(record) {
  return record.phase === "closed" || (
    record.phase !== "intake" && ["Bug", "Feature", "Enhancement", "Configuration"].includes(record.type)
  );
}
