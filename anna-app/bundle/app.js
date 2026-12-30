// BudgetWise AI — Local-first Anna App SPA
// Uses AnnaAppRuntime storage when running inside Anna, with localStorage fallback for standalone preview.
import { AnnaAppRuntime } from "/static/anna-apps/_sdk/latest/index.js";

const STORAGE_KEY = "budgetwise-ai:state:v1";

const DEFAULT_STATE = {
  wage: 24.66,
  hoursWorked: 24,
  extraAllowance: 0,
  vaultReserve: 150,
  currentDay: 5,
  transactions: [],
};

const CATEGORY_RULES = [
  { cat: "Food", keys: ["mcdonald", "kfc", "subway", "uber eats", "doordash", "coffee", "cafe", "lunch", "dinner", "breakfast", "grocery", "groceries", "woolworths", "coles", "aldi", "pizza", "burger", "sushi", "bakery", "restaurant"] },
  { cat: "Transport", keys: ["uber", "bus", "train", "metro", "opal", "myki", "tram", "fuel", "petrol", "parking", "taxi", "lyft", "ferry", "flight", "ticket"] },
  { cat: "Housing", keys: ["rent", "bond", "lease", "landlord", "accommodation", "dorm", "hostel"] },
  { cat: "Bills", keys: ["electric", "electricity", "gas", "water", "internet", "wifi", "phone", "mobile", "sim", "utility", "subscription", "netflix", "spotify", "icloud"] },
  { cat: "Education", keys: ["textbook", "book", "tuition", "course", "uni", "college", "library", "stationery", "exam", "lab"] },
  { cat: "Health", keys: ["pharmacy", "chemist", "doctor", "gp", "clinic", "medicine", "dental", "gym", "insurance", "oshc"] },
  { cat: "Entertainment", keys: ["movie", "cinema", "game", "steam", "concert", "event", "club", "bar"] },
  { cat: "Shopping", keys: ["amazon", "ikea", "kmart", "target", "shoes", "clothes", "headphone", "laptop", "charger", "bag"] },
];

let anna = null;
let state = { ...DEFAULT_STATE };

function $(id) {
  return document.getElementById(id);
}

function money(val) {
  const n = Number(val) || 0;
  return (n < 0 ? "-$" : "$") + Math.abs(n).toFixed(2);
}

function autoCategorize(desc) {
  const text = String(desc || "").toLowerCase();
  for (const rule of CATEGORY_RULES) {
    if (rule.keys.some((k) => text.includes(k))) {
      return rule.cat;
    }
  }
  return "Other";
}

function accruedBudget() {
  return state.wage * state.hoursWorked + state.extraAllowance;
}

function totalSpent() {
  return state.transactions.reduce((sum, tx) => sum + Number(tx.amount || 0), 0);
}

function dailyExpensesMap() {
  const map = {};
  for (const tx of state.transactions) {
    const d = Math.min(14, Math.max(1, Number(tx.day) || 1));
    map[d] = (map[d] || 0) + Number(tx.amount || 0);
  }
  return map;
}

// Mirrors models/fin_math_model.py cumulative OLS linear regression
function computeOLS() {
  const curDay = Math.min(14, Math.max(1, Number(state.currentDay) || 1));
  const daily = dailyExpensesMap();
  const points = [];
  let cum = 0;
  for (let d = 1; d <= curDay; d++) {
    cum += daily[d] || 0;
    points.push({ x: d, y: cum });
  }

  let slope = 0;
  let intercept = 0;
  if (points.length === 1) {
    slope = points[0].y;
    intercept = 0;
  } else {
    const n = points.length;
    const sumX = points.reduce((s, p) => s + p.x, 0);
    const sumY = points.reduce((s, p) => s + p.y, 0);
    const sumXY = points.reduce((s, p) => s + p.x * p.y, 0);
    const sumXX = points.reduce((s, p) => s + p.x * p.x, 0);
    const denom = n * sumXX - sumX * sumX;
    slope = denom !== 0 ? (n * sumXY - sumX * sumY) / denom : 0;
    intercept = (sumY - slope * sumX) / n;
  }

  const budget = accruedBudget();
  const safeBudget = Math.max(0, budget - state.vaultReserve);
  const projectedSpend = Math.max(cum, slope * 14 + intercept);
  const projectedBalance = safeBudget - projectedSpend;
  return { curDay, points, slope, intercept, projectedSpend, projectedBalance, safeBudget, isSolvent: projectedBalance >= 0 };
}

async function loadState() {
  let loaded = null;
  if (anna) {
    try {
      const res = await anna.storage.get({ key: STORAGE_KEY });
      if (res && res.value) loaded = typeof res.value === "string" ? JSON.parse(res.value) : res.value;
    } catch (_) { /* ignore */ }
  }
  if (!loaded) {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) loaded = JSON.parse(raw);
    } catch (_) { /* ignore */ }
  }
  if (loaded && typeof loaded === "object") {
    state = {
      ...DEFAULT_STATE,
      ...loaded,
      transactions: Array.isArray(loaded.transactions) ? loaded.transactions : [],
    };
  }
}

async function saveState() {
  const payload = JSON.stringify(state);
  try { localStorage.setItem(STORAGE_KEY, payload); } catch (_) { /* ignore */ }
  if (anna) {
    try {
      await anna.storage.set({ key: STORAGE_KEY, value: state });
    } catch (_) { /* ignore */ }
  }
}

function renderDashboard() {
  const budget = accruedBudget();
  const spent = totalSpent();
  const rawRemaining = budget - spent;
  const safeBalance = rawRemaining - state.vaultReserve;
  const pct = budget > 0 ? Math.min(100, (spent / budget) * 100) : 0;

  $("kpi-budget").textContent = money(budget);
  $("kpi-budget-sub").textContent = `${state.hoursWorked.toFixed(1)}h @ ${money(state.wage)}/hr`;
  $("kpi-spent").textContent = money(spent);
  $("kpi-spent-sub").textContent = `${pct.toFixed(1)}% of budget`;
  $("kpi-balance").textContent = money(safeBalance);
  $("kpi-balance-sub").textContent = `After ${money(state.vaultReserve)} vault reserve`;

  $("spend-pct-label").textContent = `${pct.toFixed(1)}%`;
  const remainingDays = Math.max(1, 14 - state.currentDay + 1);
  const safeDaily = Math.max(0, safeBalance) / remainingDays;
  $("safe-daily-label").textContent = `Safe daily: ${money(safeDaily)}/day (${remainingDays}d left)`;
  const bar = $("spend-progress-bar");
  bar.style.width = `${pct}%`;
  bar.className = "progress-fill " + (pct >= 90 ? "danger" : pct >= 70 ? "warn" : "ok");

  const tbody = $("tx-tbody");
  tbody.innerHTML = "";
  const sorted = [...state.transactions].sort((a, b) => (b.day - a.day) || (b.id - a.id));
  $("tx-empty").style.display = sorted.length ? "none" : "block";

  for (const tx of sorted) {
    const tr = document.createElement("tr");

    const tdDay = document.createElement("td");
    tdDay.textContent = `Day ${tx.day}`;
    tr.appendChild(tdDay);

    const tdDate = document.createElement("td");
    tdDate.textContent = tx.date || "";
    tdDate.className = "mono";
    tr.appendChild(tdDate);

    const tdDesc = document.createElement("td");
    tdDesc.textContent = tx.description;
    tr.appendChild(tdDesc);

    const tdCat = document.createElement("td");
    const pill = document.createElement("span");
    pill.className = "pill pill-accent";
    pill.textContent = tx.category;
    tdCat.appendChild(pill);
    tr.appendChild(tdCat);

    const tdAmt = document.createElement("td");
    tdAmt.className = "num mono red";
    tdAmt.textContent = `-${money(tx.amount)}`;
    tr.appendChild(tdAmt);

    const tdAct = document.createElement("td");
    tdAct.className = "num";
    const delBtn = document.createElement("button");
    delBtn.className = "btn-danger-xs";
    delBtn.type = "button";
    delBtn.textContent = "Remove";
    delBtn.addEventListener("click", async () => {
      state.transactions = state.transactions.filter((x) => x.id !== tx.id);
      await saveState();
      renderAll();
    });
    tdAct.appendChild(delBtn);
    tr.appendChild(tdAct);

    tbody.appendChild(tr);
  }
}

function renderForecast() {
  const ols = computeOLS();
  $("ols-slope").textContent = `${money(ols.slope)}/d`;
  $("ols-proj-spend").textContent = money(ols.projectedSpend);
  $("ols-day-info").textContent = `Based on day ${ols.curDay} of 14`;
  $("ols-proj-bal").textContent = money(ols.projectedBalance);

  const badge = $("ols-status-badge");
  if (ols.isSolvent) {
    badge.textContent = "SOLVENT";
    badge.className = "pill pill-green";
    $("ols-advice").textContent = `On track: at your current cumulative pace (${money(ols.slope)}/day), you are projected to finish the fortnight with ${money(ols.projectedBalance)} above your emergency vault.`;
  } else {
    badge.textContent = "DEFICIT WARNING";
    badge.className = "pill pill-red";
    $("ols-advice").textContent = `Watch out: at your current pace (${money(ols.slope)}/day), you are projected to dip ${money(Math.abs(ols.projectedBalance))} below your protected vault by Day 14.`;
  }

  // Inline SVG chart (actual cumulative spend + OLS trendline to Day 14)
  const svg = $("ols-chart");
  while (svg.firstChild) svg.removeChild(svg.firstChild);
  const NS = "http://www.w3.org/2000/svg";
  const W = 640, H = 220, padL = 48, padR = 20, padT = 18, padB = 30;
  const maxY = Math.max(ols.safeBudget, ols.projectedSpend, ...ols.points.map((p) => p.y), 50) * 1.1;
  const sx = (d) => padL + ((d - 1) / 13) * (W - padL - padR);
  const sy = (v) => H - padB - (Math.max(0, v) / maxY) * (H - padT - padB);

  const add = (tag, attrs) => {
    const el = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, String(v));
    svg.appendChild(el);
    return el;
  };

  // Grid lines
  for (let i = 0; i <= 4; i++) {
    const v = (maxY / 4) * i;
    const y = sy(v);
    add("line", { x1: padL, x2: W - padR, y1: y, y2: y, stroke: "rgba(255,255,255,0.08)", "stroke-width": 1 });
    const t = add("text", { x: padL - 6, y: y + 4, fill: "#94a3b8", "font-size": 10, "text-anchor": "end" });
    t.textContent = "$" + Math.round(v);
  }
  for (const d of [1, 4, 7, 10, 14]) {
    const t = add("text", { x: sx(d), y: H - 10, fill: "#94a3b8", "font-size": 10, "text-anchor": "middle" });
    t.textContent = `D${d}`;
  }

  // Safe budget ceiling line
  if (ols.safeBudget > 0) {
    add("line", { x1: padL, x2: W - padR, y1: sy(ols.safeBudget), y2: sy(ols.safeBudget), stroke: "#10b981", "stroke-dasharray": "5,4", "stroke-width": 1.5 });
  }

  // OLS trendline
  add("line", {
    x1: sx(1), y1: sy(ols.slope * 1 + ols.intercept),
    x2: sx(14), y2: sy(ols.slope * 14 + ols.intercept),
    stroke: "#818cf8", "stroke-dasharray": "6,4", "stroke-width": 2,
  });

  // Actual polyline
  const pathPts = ols.points.map((p) => `${sx(p.x).toFixed(1)},${sy(p.y).toFixed(1)}`).join(" ");
  add("polyline", { fill: "none", stroke: "#38bdf8", "stroke-width": 2.5, points: pathPts });
  for (const p of ols.points) {
    add("circle", { cx: sx(p.x), cy: sy(p.y), r: 3.5, fill: "#38bdf8" });
  }
}

function renderVisaAndTax() {
  const hours = Number($("visa-hours-input").value) || 0;
  const cap = 48;
  const pct = Math.min(100, (hours / cap) * 100);
  const bar = $("visa-progress-bar");
  bar.style.width = `${pct}%`;
  const badge = $("visa-badge");
  const remaining = cap - hours;

  if (hours > cap) {
    bar.className = "progress-fill danger";
    badge.textContent = "VISA_HOURS_RISK";
    badge.className = "pill pill-red";
    $("visa-summary").textContent = `${hours.toFixed(1)}h exceeds the 48.0h fortnightly reference cap by ${(hours - cap).toFixed(1)}h.`;
  } else if (hours >= 40) {
    bar.className = "progress-fill warn";
    badge.textContent = "NEAR CAP";
    badge.className = "pill pill-amber";
    $("visa-summary").textContent = `${hours.toFixed(1)}h logged. Only ${remaining.toFixed(1)}h left before the 48.0h fortnightly cap.`;
  } else {
    bar.className = "progress-fill ok";
    badge.textContent = "COMPLIANT";
    badge.className = "pill pill-green";
    $("visa-summary").textContent = `${hours.toFixed(1)}h logged. You have ${remaining.toFixed(1)}h remaining under the 48.0h reference cap.`;
  }

  // Exact 2026-27 AU resident Stage-3 brackets (matches backend/app.py)
  const tWage = Number($("tax-wage").value) || 0;
  const tHours = Number($("tax-hours").value) || 0;
  const grossFn = tWage * tHours;
  const annual = grossFn * 26;
  let annualTax = 0;
  if (annual <= 18200) annualTax = 0;
  else if (annual <= 45000) annualTax = (annual - 18200) * 0.15;
  else if (annual <= 135000) annualTax = 4020 + (annual - 45000) * 0.30;
  else if (annual <= 190000) annualTax = 31020 + (annual - 135000) * 0.37;
  else annualTax = 51370 + (annual - 190000) * 0.45;
  const taxFn = annualTax / 26;
  const superFn = (annual * 0.12) / 26;

  $("tax-gross").textContent = money(grossFn);
  $("tax-withheld").textContent = money(taxFn);
  $("tax-net").textContent = money(Math.max(0, grossFn - taxFn));
  $("tax-super").textContent = money(superFn);

  // Study / Work Workload Matrix (assuming 56h/wk sleep = 112 waking hrs/wk)
  const studyHrs = Math.max(0, Number($("matrix-study").value) || 0);
  const workHrs = Math.max(0, Number($("matrix-work").value) || 0);
  const totalHrs = studyHrs + workHrs;
  const freeHrs = Math.max(0, 112 - totalHrs);
  $("matrix-total").textContent = `${totalHrs.toFixed(1)} hrs`;
  $("matrix-free").textContent = `${freeHrs.toFixed(1)} hrs`;
  const mBadge = $("matrix-badge");
  if (totalHrs >= 55) {
    mBadge.textContent = "BURNOUT RISK";
    mBadge.className = "pill pill-red";
    $("matrix-advice").textContent = `Heavy week (${totalHrs.toFixed(1)}h study + work). Consider trimming optional shifts before deadlines.`;
  } else if (totalHrs >= 45) {
    mBadge.textContent = "STRETCHED";
    mBadge.className = "pill pill-amber";
    $("matrix-advice").textContent = `Busy week (${totalHrs.toFixed(1)}h combined). Protect your sleep window and plan meals ahead.`;
  } else {
    mBadge.textContent = "BALANCED";
    mBadge.className = "pill pill-green";
    $("matrix-advice").textContent = `Sustainable pace: ${totalHrs.toFixed(1)}h combined leaves ~${freeHrs.toFixed(1)} waking hours for rest and life.`;
  }
}

function renderSettingsForm() {
  $("set-wage").value = state.wage;
  $("set-hours").value = state.hoursWorked;
  $("set-extra").value = state.extraAllowance;
  $("set-vault").value = state.vaultReserve;
  $("set-day").value = state.currentDay;
  $("tx-day").value = state.currentDay;
  $("visa-hours-input").value = state.hoursWorked;
  $("tax-wage").value = state.wage;
  $("tax-hours").value = state.hoursWorked;
}

function renderAll() {
  renderDashboard();
  renderForecast();
  renderVisaAndTax();
}

function bindEvents() {
  // Tabs
  document.querySelectorAll(".tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab").forEach((b) => {
        b.classList.remove("active");
        b.setAttribute("aria-selected", "false");
      });
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      btn.setAttribute("aria-selected", "true");
      const panel = $(`tab-${btn.dataset.tab}`);
      if (panel) panel.classList.add("active");
    });
  });

  // Log expense
  $("tx-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const desc = $("tx-desc").value.trim();
    const amount = Number($("tx-amount").value);
    const day = Math.min(14, Math.max(1, Number($("tx-day").value) || state.currentDay));
    const chosenCat = $("tx-category").value;
    if (!desc || !Number.isFinite(amount) || amount <= 0) return;

    const category = chosenCat === "Auto" ? autoCategorize(desc) : chosenCat;
    state.transactions.push({
      id: Date.now(),
      day,
      date: new Date().toISOString().slice(0, 10),
      description: desc,
      category,
      amount,
    });
    if (day > state.currentDay) state.currentDay = day;
    $("tx-desc").value = "";
    $("tx-amount").value = "";
    await saveState();
    renderAll();
  });

  // Purchase check (Finola)
  $("check-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const item = $("check-item").value.trim();
    const cost = Number($("check-cost").value);
    if (!item || !Number.isFinite(cost) || cost <= 0) return;

    const budget = accruedBudget();
    const spent = totalSpent();
    const safeBalance = budget - spent - state.vaultReserve;
    const hoursNeeded = state.wage > 0 ? cost / state.wage : 0;
    const afterSafe = safeBalance - cost;
    const projectedAfter = computeOLS().projectedBalance - cost;

    let title = "Safe to Buy";
    let badge = "SAFE";
    let cls = "pill-green";
    let msg = `Buying ${item} (${money(cost)}) leaves ${money(afterSafe)} in your safe spending balance above the ${money(state.vaultReserve)} emergency vault.`;

    if (afterSafe < 0) {
      title = "Blocks Emergency Vault";
      badge = "INSUFFICIENT";
      cls = "pill-red";
      msg = `Not recommended: ${item} (${money(cost)}) exceeds your safe balance (${money(safeBalance)}) and dips ${money(Math.abs(afterSafe))} into your emergency vault.`;
    } else if (projectedAfter < 0) {
      title = "Proceed With Caution";
      badge = "PACE RISK";
      cls = "pill-amber";
      msg = `You have cash today (${money(afterSafe)} left), but at your current OLS spend rate you would end Day 14 ${money(Math.abs(projectedAfter))} below your vault reserve.`;
    }

    $("check-result").classList.remove("hidden");
    $("verdict-title").textContent = title;
    const vb = $("verdict-badge");
    vb.textContent = badge;
    vb.className = `pill ${cls}`;
    $("verdict-summary").textContent = msg;

    const metrics = $("verdict-metrics");
    metrics.innerHTML = "";
    for (const [label, value] of [
      ["Work Hours Needed", `${hoursNeeded.toFixed(1)} hrs`],
      ["Safe Balance After", money(afterSafe)],
      ["Projected Day-14", money(projectedAfter)],
      ["Visa Cap Impact", `${(state.hoursWorked + hoursNeeded).toFixed(1)} / 48h`],
    ]) {
      const div = document.createElement("div");
      div.className = "mini-stat";
      const sp = document.createElement("span");
      sp.textContent = label;
      const st = document.createElement("strong");
      st.textContent = value;
      div.appendChild(sp);
      div.appendChild(st);
      metrics.appendChild(div);
    }
  });

  // Visa, Tax & Study/Work Matrix live updates
  ["visa-hours-input", "tax-wage", "tax-hours", "matrix-study", "matrix-work"].forEach((id) => {
    $(id).addEventListener("input", renderVisaAndTax);
  });

  // Settings save
  $("settings-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    state.wage = Math.max(1, Number($("set-wage").value) || 24.66);
    state.hoursWorked = Math.max(0, Number($("set-hours").value) || 0);
    state.extraAllowance = Math.max(0, Number($("set-extra").value) || 0);
    state.vaultReserve = Math.max(0, Number($("set-vault").value) || 0);
    state.currentDay = Math.min(14, Math.max(1, Number($("set-day").value) || 1));
    await saveState();
    renderSettingsForm();
    renderAll();
    $("settings-saved").textContent = "Saved!";
    setTimeout(() => { $("settings-saved").textContent = ""; }, 2000);
  });

  // Demo data
  $("btn-demo").addEventListener("click", async () => {
    const today = new Date().toISOString().slice(0, 10);
    state = {
      wage: 24.66,
      hoursWorked: 32,
      extraAllowance: 100,
      vaultReserve: 200,
      currentDay: 6,
      transactions: [
        { id: 1, day: 1, date: today, description: "Woolworths groceries", category: "Food", amount: 54.2 },
        { id: 2, day: 2, date: today, description: "Opal bus pass top-up", category: "Transport", amount: 30.0 },
        { id: 3, day: 3, date: today, description: "McDonalds lunch", category: "Food", amount: 14.9 },
        { id: 4, day: 4, date: today, description: "Mobile SIM plan", category: "Bills", amount: 25.0 },
        { id: 5, day: 5, date: today, description: "Coffee on campus", category: "Food", amount: 6.5 },
        { id: 6, day: 6, date: today, description: "Course textbook PDF", category: "Education", amount: 42.0 },
      ],
    };
    await saveState();
    renderSettingsForm();
    renderAll();
  });

  // Reset fortnight
  $("btn-reset").addEventListener("click", async () => {
    state.transactions = [];
    state.currentDay = 1;
    await saveState();
    renderSettingsForm();
    renderAll();
  });

  // Copy JSON (sandboxed macOS WebView-friendly fallback)
  $("btn-copy-json").addEventListener("click", async () => {
    const btn = $("btn-copy-json");
    const text = JSON.stringify(state, null, 2);
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(text);
        btn.textContent = "Copied!";
      } else {
        throw new Error("clipboard unavailable");
      }
    } catch (_) {
      btn.textContent = "Use Export";
    }
    setTimeout(() => { btn.textContent = "Copy JSON"; }, 1800);
  });

  // Export JSON (wrapped safely for sandboxed iframes)
  $("btn-export").addEventListener("click", () => {
    try {
      const blob = new Blob([JSON.stringify(state, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `budgetwise-fortnight-${new Date().toISOString().slice(0, 10)}.json`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (_) {
      $("btn-export").textContent = "Blocked in sandbox";
      setTimeout(() => { $("btn-export").textContent = "Export JSON"; }, 2000);
    }
  });
}

async function main() {
  const now = new Date();
  $("date-banner").textContent = now.toLocaleDateString(undefined, { weekday: "short", year: "numeric", month: "short", day: "numeric" }) + " · Fortnightly Cycle";

  try {
    anna = await AnnaAppRuntime.connect();
    await anna.window.set_title({ title: "BudgetWise AI" });
    $("host-badge").textContent = "Anna Connected";
    $("host-badge").className = "pill pill-green";
  } catch (_) {
    anna = null;
    $("host-badge").textContent = "Standalone Preview";
    $("host-badge").className = "pill pill-muted";
  }

  await loadState();
  bindEvents();
  renderSettingsForm();
  renderAll();
}

main();
