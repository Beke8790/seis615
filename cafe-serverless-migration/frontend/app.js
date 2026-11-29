// Deployed API base URL (CloudFormation output ApiUrl)
const API_BASE_URL = "https://yyz3q752j9.execute-api.us-east-1.amazonaws.com/dev";
const $ = (id) => document.getElementById(id);
const state = { menu: [], cart: new Map() };

function money(n) { return Number(n || 0).toFixed(2); }
function show(el, on = true) { el.classList.toggle("hidden", !on); }
function setStatus(el, msg, type = "") { el.textContent = msg; el.className = `status ${type}`.trim(); show(el, !!msg); }

function switchView(name, scrollId) {
  document.querySelectorAll(".view").forEach(v => v.classList.add("hidden"));
  document.querySelectorAll(".topnav a[data-view]").forEach(a => {
    const isHomeAnchor = !!a.dataset.scroll;
    a.style.display = (isHomeAnchor && name !== "home") ? "none" : "";
    a.classList.toggle("active", a.dataset.view === name && !a.dataset.scroll);
  });
  const view = $(`view-${name}`);
  if (view) view.classList.remove("hidden");
  if (name === "menu" && state.menu.length === 0) loadMenu();
  if (name === "history") loadOrderHistory();
  if (scrollId) { const el = $(scrollId); if (el) el.scrollIntoView({ behavior: "smooth" }); }
  else window.scrollTo({ top: 0, behavior: "smooth" });
}

async function api(path, opts = {}) {
  const headers = { "Content-Type": "application/json", ...(opts.headers || {}) };
  const res = await fetch(`${API_BASE_URL}${path}`, { ...opts, headers });
  const text = await res.text();
  let data = {}; try { data = text ? JSON.parse(text) : {}; } catch { data = { raw: text }; }
  if (!res.ok) throw Object.assign(new Error(data.error || `Request failed (${res.status})`), { status: res.status, data });
  return data;
}

function groupMenu(items) {
  const groups = new Map();
  for (const item of items) {
    const name = item.productGroupName || item.product_group_name || "Menu";
    const num = Number(item.productGroupNumber ?? item.product_group ?? 999);
    const key = `${num}:${name}`;
    if (!groups.has(key)) groups.set(key, { name, num, items: [] });
    groups.get(key).items.push(item);
  }
  return [...groups.values()].sort((a, b) => a.num - b.num || a.name.localeCompare(b.name));
}

function renderMenu() {
  const root = $("menu-groups");
  root.innerHTML = "";
  const groups = groupMenu(state.menu);
  if (groups.length === 0) { root.innerHTML = '<br><p class="center">There are no items on the menu.</p>'; return; }
  for (const group of groups) {
    const section = document.createElement("div");
    section.innerHTML = `<hr><div class="cursiveText"><p>${group.name}</p></div><div class="row"></div>`;
    const row = section.querySelector(".row");
    for (const item of group.items) {
      const id = String(item.productId || item.sourceProductId || item.id || item.SK?.split("#")[1] || "");
      const img = item.imageUrl || item.image_url || "images/default-image.jpg";
      const qty = state.cart.get(id)?.quantity || 0;
      const col = document.createElement("div");
      col.className = "column";
      col.innerHTML = `
        <div class="card">
          <img src="${img}" style="width:100%" alt="${item.name || ""}" onerror="this.style.display='none'">
          <div class="container">
            <h2 class="productTitle">${item.name || ""}</h2>
            <p class="center">$${money(item.price)}</p>
            <p class="center">${item.description || ""}</p>
            <div class="center">Quantity: <input name="quantity" type="number" min="0" max="15" value="${qty}" maxlength="2"></div>
            <br>
          </div>
        </div>`;
      col.querySelector("input").addEventListener("change", (e) => {
        const q = Math.max(0, Math.min(15, parseInt(e.target.value || "0", 10)));
        e.target.value = q;
        if (q === 0) state.cart.delete(id);
        else state.cart.set(id, { productId: id, name: item.name || "Item", quantity: q, unitPrice: Number(item.price || 0) });
        updateTotal();
      });
      row.appendChild(col);
    }
    section.appendChild(document.createElement("div")).style.clear = "both";
    root.appendChild(section);
  }
}

function updateTotal() {
  let total = 0;
  for (const e of state.cart.values()) total += e.quantity * e.unitPrice;
  $("orderTotal").textContent = money(total);
}

async function loadMenu() {
  setStatus($("menu-status"), "Loading menu...");
  try {
    const data = await api("/menu");
    state.menu = data.items || [];
    renderMenu(); updateTotal();
    setStatus($("menu-status"), state.menu.length ? "" : "No menu items found.");
  } catch (err) { setStatus($("menu-status"), `Failed to load menu: ${err.message}`, "error"); }
}

function renderOrderConfirmation(order) {
  if (!order) { $("order-confirmation").innerHTML = ""; return; }
  const items = order.items || [];
  $("order-confirmation").innerHTML = `
    <hr><div class="cursiveText"><p>Order Confirmation</p></div>
    <p class="center">Thank for your order! It will be available for pickup within 15 minutes. Your order number and details are shown below.</p>
    <div>
      <p><b>Order Number: ${order.orderId || ""}&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Date: ${(order.createdAt||"").slice(0,10)}&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Time: ${(order.createdAt||"").slice(11,19)}&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Total Amount: $${money(order.total)}</b></p>
      <table style="width:80%"><tr><th>Item</th><th>Price</th><th>Quantity</th><th>Amount</th></tr>
      ${items.map(i => `<tr><td align="center">${i.name || i.productId || ""}</td><td align="center">$${money(i.unitPrice)}</td><td align="center">${i.quantity}</td><td align="center">$${money(i.lineTotal)}</td></tr>`).join("")}
      </table>
    </div>`;
}

async function submitOrder() {
  const items = [...state.cart.values()].map(i => ({ productId: i.productId, name: i.name, quantity: i.quantity, unitPrice: i.unitPrice }));
  if (items.length === 0) { alert('Please select at least one item to buy.'); return false; }
  setStatus($("order-status"), "Submitting order...");
  $("submitOrderBtn").disabled = true;
  try {
    const payload = { customerId: `GUEST-WEB-${crypto.randomUUID ? crypto.randomUUID() : Date.now()}`, items };
    const data = await api("/orders", { method: "POST", body: JSON.stringify(payload), headers: { "X-Idempotency-Key": crypto.randomUUID ? crypto.randomUUID() : String(Date.now()) } });
    setStatus($("order-status"), "", "");
    renderOrderConfirmation(data.order);
    state.cart.clear();
    document.querySelectorAll('#menu-groups input[type="number"]').forEach(i => i.value = 0);
    updateTotal();
  } catch (err) { setStatus($("order-status"), `Order failed: ${err.message}`, "error"); }
  finally { $("submitOrderBtn").disabled = false; }
  return false;
}

function resetOrder() {
  state.cart.clear();
  document.querySelectorAll('#menu-groups input[type="number"]').forEach(i => i.value = 0);
  updateTotal(); setStatus($("order-status"), ""); $("order-confirmation").innerHTML = "";
}

function renderOrders(orders) {
  const root = $("history-result");
  if (!orders || orders.length === 0) {
    root.innerHTML = '<p class="center">You have no orders at this time.</p><hr>';
    return;
  }
  let html = "";
  for (const order of orders) {
    const items = order.items || [];
    html += `<div>
      <p><b>Order Number: ${order.orderId || ""}&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Date: ${(order.createdAt||"").slice(0,10)}&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Time: ${(order.createdAt||"").slice(11,19)}&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Total Amount: $${money(order.total)}</b></p>
      <table style="width:80%"><tr><th>Item</th><th>Price</th><th>Quantity</th><th>Amount</th></tr>
      ${items.map(i => `<tr><td align="center">${i.name || i.productId || ""}</td><td align="center">$${money(i.unitPrice)}</td><td align="center">${i.quantity}</td><td align="center">$${money(i.lineTotal)}</td></tr>`).join("")}
      </table>
    </div><hr>`;
  }
  root.innerHTML = html;
}

async function loadOrderHistory() {
  setStatus($("history-status"), "Loading order history...");
  try {
    const data = await api("/orders?all=true");
    const orders = data.orders || [];
    renderOrders(orders);
    setStatus($("history-status"), "");
  } catch (err) {
    setStatus($("history-status"), `Failed to load order history: ${err.message}`, "error");
    $("history-result").innerHTML = "";
  }
}

function wire() {
  document.querySelectorAll(".topnav a[data-view]").forEach(a => a.addEventListener("click", (e) => { e.preventDefault(); switchView(a.dataset.view, a.dataset.scroll); }));
  $("submitOrderBtn").addEventListener("click", submitOrder);
  $("resetOrderBtn").addEventListener("click", resetOrder);
  const hash = location.hash.replace("#", "");
  if (hash === "aboutUs" || hash === "contactUs") switchView("home", hash);
  else switchView(["home", "menu", "history", "orderHistory"].includes(hash) ? (hash === "orderHistory" ? "history" : hash) : "home");
}

wire();