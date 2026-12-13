const element = id => document.getElementById(id);
const branch = element("branch");
const date = element("date");
const pending = new WeakMap();
let ledgerPage = 1;
let leaderboardRows = [];
let leaderboardSort = { key: "talk_time", direction: -1 };

function formatINR(value) {
  return new Intl.NumberFormat("en-IN", {
    style: "currency", currency: "INR", maximumFractionDigits: 2, minimumFractionDigits: 0,
  }).format(value);
}

function escapeHTML(value) {
  const entities = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
  return String(value).replace(/[&<>"']/g, char => entities[char]);
}

function istTime(value) {
  return new Intl.DateTimeFormat("en-GB", {
    hour: "2-digit", minute: "2-digit", hourCycle: "h23", timeZone: "Asia/Kolkata",
  }).format(value);
}

function displayDate(value) {
  return new Intl.DateTimeFormat("en-GB", {
    day: "2-digit", month: "short", year: "numeric", timeZone: "UTC",
  }).format(new Date(value));
}

function apiPath(path, params) {
  const query = new URLSearchParams(Object.entries(params).filter(([, value]) => value !== ""));
  return "/api/" + path + (query.size ? "?" + query : "");
}

async function request(url, options) {
  const response = await fetch(url, options);
  if (!response.ok) throw new Error("HTTP " + response.status);
  return response.json();
}

function showStatus(target, message, kind = "") {
  target.replaceChildren();
  const status = document.createElement("p");
  status.className = ("status " + kind).trim();
  status.role = kind === "error" ? "alert" : "status";
  status.textContent = message;
  target.append(status);
}

async function loadSection(id, url, render, options = {}) {
  const target = element(id);
  pending.get(target)?.abort();
  const controller = new AbortController();
  pending.set(target, controller);
  showStatus(target, "Loading…", "loading");
  try {
    const data = await request(url, { ...options, signal: controller.signal });
    if (!controller.signal.aborted) render(target, data);
  } catch (error) {
    if (!controller.signal.aborted) showStatus(target, "Unable to load this section (" + error.message + ").", "error");
  }
}

function table(headers, rows) {
  return '<div class="table-wrap"><table><thead><tr>' + headers.join("") +
    "</tr></thead><tbody>" + rows.join("") + "</tbody></table></div>";
}

function heads(...labels) {
  return labels.map(label => "<th scope=\"col\">" + label + "</th>");
}

function cells(...values) {
  return "<tr>" + values.map(value => "<td>" + value + "</td>").join("") + "</tr>";
}

function loadKpis() {
  loadSection("kpi-content", apiPath("kpis", { date: date.value, branch: branch.value }), renderKpis);
}

function renderKpis(target, data) {
  const tiles = [
    ["Today's Collection", formatINR(data.today_collection)],
    ["Collection Efficiency", data.collection_efficiency + "%"],
    ["PTPs", data.ptps],
    ["Active Agents", data.active_agents],
  ];
  target.innerHTML = '<div class="kpi-row">' + tiles.map(([label, value]) =>
    '<article class="kpi-tile"><span class="metric-label">' + label +
    '</span><strong class="metric-value">' + value + "</strong></article>").join("") + "</div>";
}

function loadDaily() {
  loadSection("daily-content", apiPath("daily", { end_date: date.value, days: 7, branch: branch.value }), (target, rows) => {
    const max = Math.max(1, ...rows.map(row => Math.abs(row.net_collection)));
    target.innerHTML = table(heads("Date", "Net collection", "Relative volume"), rows.map(row =>
      '<tr><td>' + displayDate(row.date) + '</td><td class="numeric">' + formatINR(row.net_collection) +
      '</td><td><span class="amount-bar" style="width:' + (Math.abs(row.net_collection) / max * 100) +
      '%" aria-hidden="true"></span></td></tr>'));
  });
}

async function loadLoanOptions() {
  const selections = [element("call-loan"), element("reminder-loan")];
  const key = branch.value;
  for (const select of selections) {
    select.disabled = true;
    select.replaceChildren(new Option("Loading loans…", ""));
  }
  try {
    const rows = await request(apiPath("loans", { branch: key }));
    if (key !== branch.value) return;
    for (const select of selections) {
      select.replaceChildren(new Option("Choose a loan", ""), ...rows.map(row =>
        new Option(row.id + " · " + row.name + " · " + row.phone, row.id)));
      select.disabled = false;
    }
  } catch (error) {
    if (key !== branch.value) return;
    for (const select of selections) select.replaceChildren(new Option("Unable to load loans", ""));
  }
}

function post(body) {
  return { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
}

function loadDialer(event) {
  event.preventDefault();
  const loan_id = element("call-loan").value;
  if (!loan_id) return;
  const payload = { loan_id, call_type: element("call-type").value, at: element("call-time").value };
  loadSection("call-content", "/api/dialer/call", (target, result) =>
    showStatus(target, (result.allowed ? "Allowed" : "Blocked") + " · " + result.reason +
      " · " + result.latency_ms + " ms", result.allowed ? "" : "error"), post(payload));
}

function loadWhatsApp() {
  loadSection("whatsapp-content", "/api/whatsapp/log", (target, rows) => {
    if (!rows.length) return showStatus(target, "No reminders sent.");
    target.innerHTML = table(heads("Loan", "Time", "Status", "Provider"), rows.map(row =>
      cells(escapeHTML(row.loan_id), displayDate(row.created_at_utc) + " " + istTime(new Date(row.created_at_utc)),
        escapeHTML(row.status), escapeHTML(row.provider_code + " · " + row.provider_message))));
  });
}

function sendReminder(event) {
  event.preventDefault();
  const loan_id = element("reminder-loan").value;
  if (!loan_id) return;
  loadSection("reminder-status", "/api/whatsapp/send", (target, result) => {
    showStatus(target, result.status === "sent" ? "Reminder sent." : "Reminder failed · " +
      result.provider_code + " · " + result.provider_message, result.status === "failed" ? "error" : "");
    loadWhatsApp();
  }, post({ loan_id }));
}

function loadDpd() {
  loadSection("dpd-content", apiPath("dpd-buckets", { branch: branch.value }), renderDpd);
}

function renderDpd(target, rows) {
  target.innerHTML = '<div class="bucket-grid">' + rows.map(row =>
    '<article class="bucket"><strong>' + escapeHTML(row.bucket) + " days</strong><span>" +
    row.count + " loans · " + formatINR(row.outstanding) + "</span><small>" +
    escapeHTML(row.agents.join(", ") || "No agents") + "</small></article>").join("") + "</div>";
}

const leaderboardColumns = [
  ["name", "Agent"], ["calls", "Calls"], ["talk_time", "Talk time"], ["collected", "Collected"],
];

function leaderboardCell(row, key) {
  return key === "collected" ? formatINR(row[key]) : String(row[key]);
}

function compareLeaderboard(left, right, key) {
  if (key === "name") return left.name.localeCompare(right.name);
  const field = key === "talk_time" ? "talk_time_sec" : key;
  return left[field] - right[field];
}

function renderLeaderboard(target) {
  const { key, direction } = leaderboardSort;
  const rows = [...leaderboardRows].sort((left, right) => direction * compareLeaderboard(left, right, key));
  const headers = leaderboardColumns.map(([column, label]) => {
    const sort = column === key ? (direction === 1 ? "ascending" : "descending") : "none";
    return '<th scope="col" aria-sort="' + sort + '"><button data-sort="' + column + '">' + label +
      (column === key ? (direction === 1 ? " ↑" : " ↓") : "") + "</button></th>";
  });
  target.innerHTML = table(headers, rows.map(row => cells(...leaderboardColumns.map(([column]) =>
    escapeHTML(leaderboardCell(row, column))))));
}

function loadLeaderboard() {
  loadSection("leaderboard-content", apiPath("leaderboard", { date: date.value }), (target, rows) => {
    leaderboardRows = rows;
    renderLeaderboard(target);
  });
}

function ledgerRow(row) {
  const loan = escapeHTML(row.loan_id);
  return '<tr data-loan="' + loan + '"><td>' + istTime(new Date(row.timestamp)) +
    '</td><td><button class="customer-link">' + escapeHTML(row.customer_name) + "</button></td><td>" + loan +
    "</td><td>" + escapeHTML(row.kind) +
    '</td><td class="numeric">' + formatINR(row.amount) + "</td><td>" + escapeHTML(row.description) + "</td></tr>";
}

function loadLedger() {
  const selectedDate = date.value;
  const page = ledgerPage;
  loadSection("ledger-content", apiPath("ledger", {
    date: selectedDate, branch: branch.value, page, q: element("ledger-search").value.trim(),
  }), (target, data) => {
    const pageCount = Math.max(1, Math.ceil(data.total_rows / data.page_size));
    const controls = '<div class="pagination"><button data-page="' + (page - 1) + '"' +
      (page === 1 ? " disabled" : "") + '>Previous</button><span>Page ' + page + " of " + pageCount +
      ' · ' + data.total_rows + ' entries</span><button data-page="' + (page + 1) + '"' +
      (page >= pageCount ? " disabled" : "") + ">Next</button></div>";
    target.innerHTML = (data.rows.length ? table(heads("Time · IST", "Customer", "Loan", "Type", "Amount", "Details"),
      data.rows.map(ledgerRow)) : '<p class="status">No ledger entries match the filters.</p>') +
      controls + '<p class="ledger-total">Net total for ' + displayDate(selectedDate) + ": " +
      formatINR(data.net_total) + "</p>";
  });
}

function loadCustomer(loanId) {
  const drawer = element("customer-drawer");
  if (!drawer.open) drawer.showModal();
  loadSection("customer-content", "/api/customers/" + encodeURIComponent(loanId), (target, row) => {
    const details = [["Customer", row.customer_name], ["Loan", row.id], ["Phone", row.phone], ["Branch", row.branch],
      ["Agent", row.agent], ["Status", row.status], ["Days past due", row.dpd], ["Principal", formatINR(row.principal)],
      ["Outstanding", formatINR(row.outstanding_amount)], ["EMI", formatINR(row.emi_amount)]];
    target.innerHTML = '<dl class="customer-details">' + details.map(([label, value]) =>
      "<dt>" + label + "</dt><dd>" + escapeHTML(value) + "</dd>").join("") + "</dl>";
  });
}

function refreshDate() {
  loadKpis();
  loadDaily();
  loadLeaderboard();
  ledgerPage = 1;
  loadLedger();
}

function refreshBranch() {
  loadKpis();
  loadDaily();
  loadDpd();
  loadLoanOptions();
  ledgerPage = 1;
  loadLedger();
}

async function loadMeta() {
  try {
    const meta = await request("/api/meta");
    branch.append(...meta.branches.map(name => new Option(name, name)));
    date.min = meta.dates[0];
    date.max = meta.dates.at(-1);
  } catch (error) {
    const target = element("meta-error");
    target.textContent = "Unable to load branch and date options.";
    target.hidden = false;
  }
}

element("call-time").value = istTime(new Date());
element("call-form").addEventListener("submit", loadDialer);
element("reminder-form").addEventListener("submit", sendReminder);
branch.addEventListener("change", refreshBranch);
date.addEventListener("change", () => { if (date.value) refreshDate(); });
element("ledger-search").addEventListener("input", () => { ledgerPage = 1; loadLedger(); });
element("leaderboard-content").addEventListener("click", event => {
  const key = event.target.closest("[data-sort]")?.dataset.sort;
  if (!key) return;
  leaderboardSort = { key, direction: key === leaderboardSort.key ? -leaderboardSort.direction : 1 };
  renderLeaderboard(element("leaderboard-content"));
});
element("ledger-content").addEventListener("click", event => {
  const loan = event.target.closest("[data-loan]");
  const page = event.target.closest("[data-page]");
  if (loan) loadCustomer(loan.dataset.loan);
  if (page) {
    ledgerPage = Number(page.dataset.page);
    loadLedger();
  }
});
loadMeta();
refreshDate();
loadDpd();
loadLoanOptions();
loadWhatsApp();
