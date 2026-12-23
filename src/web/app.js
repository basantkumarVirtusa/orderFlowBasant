// OrderFlow console. Vanilla JS, no dependencies. All API values are written with textContent,
// never as HTML, so response data cannot inject markup.
(function () {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const state = { lastOrderId: null };

  function actor() { return $("actor").value; }

  function setMessage(text, isError) {
    const el = $("message");
    el.textContent = text || "";
    el.classList.toggle("error", Boolean(isError));
  }

  function el(tag, text, className) {
    const node = document.createElement(tag);
    if (text !== undefined && text !== null) node.textContent = String(text);
    if (className) node.className = className;
    return node;
  }

  async function api(method, path, body) {
    const options = { method, headers: { "X-User-Id": actor(), "Content-Type": "application/json" } };
    if (body !== undefined) options.body = JSON.stringify(body);
    const response = await fetch(path, options);
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(`${response.status} ${data.message || data.error || "request failed"}`);
    }
    return data;
  }

  function roleOf(userId) {
    if (userId.startsWith("admin")) return "admin";
    if (userId.startsWith("wh-worker")) return "worker";
    return "customer";
  }

  function applyRole() {
    const role = roleOf(actor());
    $("customer-panel").classList.toggle("hidden", role !== "customer");
    $("worker-actions").classList.toggle("hidden", role !== "worker");
    $("admin-panel").classList.toggle("hidden", role !== "admin");
    if (role === "admin") loadMetrics();
  }

  function renderTimeline(data) {
    const list = $("timeline");
    list.replaceChildren();
    data.events.forEach((event) => {
      const item = el("li");
      item.append(el("strong", event.to_state), el("span", " (" + event.reason_code + ")"));
      item.append(el("span", event.occurred_at, "when"));
      list.append(item);
    });
    const warehouse = data.warehouse ? data.warehouse.name + " (" + data.warehouse.warehouse_id + ")" : "Not yet assigned";
    const tracking = data.tracking_id || "Not yet packed";
    $("timeline-meta").textContent = "Current: " + data.current_state + " | Warehouse: " + warehouse + " | Tracking: " + tracking;
  }

  async function loadTimeline() {
    const orderId = $("order-id").value.trim();
    if (!orderId) return setMessage("Enter an order ID.", true);
    try {
      renderTimeline(await api("GET", `/orders/${encodeURIComponent(orderId)}/timeline`));
      setMessage("Timeline loaded.");
    } catch (err) { setMessage(err.message, true); }
  }

  async function act(path, body, success) {
    const orderId = $("order-id").value.trim();
    if (!orderId) return setMessage("Enter an order ID.", true);
    try {
      const data = await api("POST", `/orders/${encodeURIComponent(orderId)}/${path}`, body);
      setMessage(success(data));
      await loadTimeline();
      if (roleOf(actor()) === "admin") loadMetrics();
    } catch (err) { setMessage(err.message, true); }
  }

  async function submitOrder(event) {
    event.preventDefault();
    const quantity = Number($("qty").value);
    const body = {
      lines: [{ sku: $("sku").value, quantity, unit_price: $("sku").value === "SKU-1001" ? "19.99" : "5.00" }],
      ship_to: { name: "Demo Customer", line1: "1 Synthetic Way", city: "Springfield", postal_code: "00001", region: $("region").value },
    };
    try {
      const data = await api("POST", "/orders", body);
      state.lastOrderId = data.order_id;
      $("order-id").value = data.order_id;
      setMessage(`Order ${data.order_id} is ${data.state}.`);
      await loadTimeline();
    } catch (err) { setMessage(err.message, true); }
  }

  async function cancelOrder() {
    await act("cancel", undefined, (data) => `Order cancelled. Refund ${data.refund.amount} ${data.refund.currency} issued (stub).`);
  }

  async function loadMetrics() {
    try {
      const m = await api("GET", "/admin/metrics");
      renderMetrics(m);
      setMessage("Metrics refreshed.");
    } catch (err) { setMessage(err.message, true); }
  }

  function renderMetrics(m) {
    $("as-of").textContent = "As of " + m.as_of;

    $("sla-value").textContent = String(m.sla_breaches);
    const note = $("sla-note");
    note.textContent = m.sla_breaches > 0
      ? "Breach: orders over the " + m.sla_window_hours + "h placeholder window"
      : "Within the " + m.sla_window_hours + "h placeholder window";
    note.classList.toggle("breach", m.sla_breaches > 0);

    const tiles = $("throughput-tiles");
    tiles.replaceChildren(el("span", "Pick-pack throughput (today)", "tile-label"));
    Object.entries(m.pick_pack_throughput).forEach(([warehouse, counts]) => {
      tiles.append(el("span", `${warehouse}: ${counts.picked} picked, ${counts.packed} packed`, "tile-value"));
    });

    const capacity = $("capacity");
    capacity.replaceChildren();
    m.warehouses.forEach((w) => {
      const pct = Number(w.utilisation_pct);
      const row = el("div", null, "bar-row");
      row.append(el("span", `${w.name} (${w.warehouse_id})`));
      const track = el("div", null, "bar-track");
      const fill = el("div", null, "bar-fill");
      fill.style.width = Math.min(pct, 100) + "%";
      track.append(fill);
      track.setAttribute("role", "img");
      track.setAttribute("aria-label", `${pct.toFixed(2)} percent of daily capacity`);
      row.append(track, el("span", `${w.utilisation_pct}%`, "bar-value"));
      capacity.append(row);
    });
    capacity.append(el("p", "Assigned today versus daily capacity. Percentages are Decimal values from the server.", "meta"));

    const body = $("volume");
    body.replaceChildren();
    const days = Object.keys(m.daily_volume);
    if (days.length === 0) {
      const row = el("tr");
      const cell = el("td", "No orders yet");
      cell.colSpan = 3;
      row.append(cell);
      body.append(row);
    }
    days.forEach((day) => {
      Object.entries(m.daily_volume[day]).forEach(([status, count]) => {
        const row = el("tr");
        row.append(el("td", day), el("td", status), el("td", count, "num"));
        body.append(row);
      });
    });
  }

  $("order-form").addEventListener("submit", submitOrder);
  $("lookup-form").addEventListener("submit", (event) => { event.preventDefault(); loadTimeline(); });
  $("cancel").addEventListener("click", cancelOrder);
  $("pick").addEventListener("click", () => {
    act("pick", { collected: [{ sku: "SKU-1001", quantity: 1 }] }, () => "Pick recorded. Order is PICKED.");
  });
  $("pack").addEventListener("click", () => {
    act("pack", undefined, (data) => `Packed. Tracking ${data.tracking_id}.`);
  });
  $("actor").addEventListener("change", applyRole);
  $("theme").addEventListener("click", () => {
    const root = document.documentElement;
    const current = root.getAttribute("data-theme");
    const dark = current ? current === "dark" : window.matchMedia("(prefers-color-scheme: dark)").matches;
    root.setAttribute("data-theme", dark ? "light" : "dark");
  });

  applyRole();
})();
