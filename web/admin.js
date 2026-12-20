// The admin panel. Every text from the server is shown with textContent, never innerHTML: the chat log
// contains what customers typed, and that must never run as HTML.

const $ = (id) => document.getElementById(id);
let dishes = [];

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

async function api(path, options = {}) {
  const response = await fetch(`/admin/api/${path}`, {
    ...options,
    headers: { "Content-Type": "application/json" },
    body: options.body && JSON.stringify(options.body),
  });
  if (response.status === 401 && path !== "login") showLogin();
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = Array.isArray(data.detail) ? data.detail[0].msg : data.detail;
    throw new Error(detail || "Something went wrong.");
  }
  return data;
}

function showLogin() {
  $("app").classList.add("hidden");
  $("login").classList.remove("hidden");
  $("password").focus();
}

async function showApp() {
  await loadMenu();  // fails with 401 when not logged in
  $("login").classList.add("hidden");
  $("app").classList.remove("hidden");
}

// ---------------------------------------------------------------- menu

const price = (dish) => (dish.price == null ? "" : `Rs ${dish.price.toLocaleString("en")}`);

async function loadMenu() {
  dishes = await api("menu");
  const select = $("category");
  const categories = [...new Set(dishes.map((d) => d.category || "Other"))].sort();
  select.replaceChildren(new Option("All categories", ""), ...categories.map((c) => new Option(c, c)));
  renderMenu();
}

function renderMenu() {
  const words = $("search").value.trim().toLowerCase();
  const category = $("category").value;
  const shown = dishes.filter((d) => (!category || (d.category || "Other") === category)
    && `${d.name} ${d.description || ""}`.toLowerCase().includes(words));
  $("menu-list").replaceChildren(...shown.map(dishCard));
  const soldOut = dishes.filter((d) => d.sold_out).length;
  $("menu-status").textContent = `${shown.length} of ${dishes.length} dishes · ${soldOut} sold out`;
}

function dishCard(dish) {
  const card = el("article", dish.sold_out ? "mitem sold" : "mitem");
  const head = el("div", "head");
  head.append(el("span", "name", dish.name), el("span", "muted", dish.category || ""), el("span", "price", price(dish)));
  card.append(head);
  if (dish.sizes.length) {
    card.append(el("p", "muted", dish.sizes.map((s) => `${s.name} Rs ${s.price.toLocaleString("en")}`).join(" · ")));
  }
  card.append(el("p", "desc", dish.description || "No description."));

  const row = el("div", "row");
  const toggle = el("label", "switch");
  const box = el("input");
  box.type = "checkbox";
  box.checked = dish.sold_out;
  box.setAttribute("aria-label", `${dish.name} sold out`);
  box.addEventListener("change", () => save(dish, { sold_out: box.checked }, box));
  toggle.append(box, el("span"));
  const status = el("span", "status", dish.sold_out ? "Sold out" : "Available");
  const left = el("div", "row");
  left.append(toggle, status);
  const edit = el("button", "btn small", "Edit");
  edit.type = "button";
  edit.addEventListener("click", () => card.append(editor(dish, edit)));
  row.append(left, edit);
  card.append(row);
  return card;
}

function editor(dish, editButton) {
  editButton.disabled = true;
  const form = el("form", "editor");
  const priceField = el("label", "field", "Price (Rs)");
  const priceInput = el("input");
  Object.assign(priceInput, { type: "number", min: 1, max: 1000000, step: 1, value: dish.price ?? "" });
  priceInput.disabled = dish.sizes.length > 0;
  priceField.append(priceInput);
  if (priceInput.disabled) priceField.append(el("span", "muted", "This dish has sizes: edit them in the Excel file."));
  const descField = el("label", "field", "Description");
  const descInput = el("textarea");
  descInput.maxLength = 500;
  descInput.value = dish.description || "";
  descField.append(descInput);
  const error = el("p", "error");
  const actions = el("div", "actions");
  const saveButton = el("button", "btn primary small", "Save");
  const cancel = el("button", "btn small", "Cancel");
  cancel.type = "button";
  cancel.addEventListener("click", () => { form.remove(); editButton.disabled = false; });
  actions.append(saveButton, cancel);
  form.append(priceField, descField, error, actions);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const changes = { description: descInput.value };
    if (!priceInput.disabled) changes.price = Number(priceInput.value);
    if (!priceInput.disabled && !(changes.price > 0)) { error.textContent = "The price must be more than 0."; return; }
    saveButton.disabled = true;
    try { await save(dish, changes); } catch (e) { error.textContent = e.message; saveButton.disabled = false; }
  });
  return form;
}

async function save(dish, changes, input) {
  if (input) input.disabled = true;
  try {
    Object.assign(dish, await api(`menu/${dish.id}`, { method: "PATCH", body: changes }));
  } catch (e) {
    if (!input) throw e;
    alert(e.message);
  }
  renderMenu();
}

// ---------------------------------------------------------------- chat log

async function loadChats() {
  const list = $("chat-list");
  const chats = await api("chats");
  if (!chats.length) return list.replaceChildren(el("p", "muted", "No questions yet."));
  list.replaceChildren(...chats.map((c) => {
    const card = el("article", "chat");
    const time = el("time", "", new Date(c.created_at).toLocaleString());
    time.dateTime = c.created_at;
    card.append(time, el("p", "q", c.question), el("p", "", c.reply));
    if (c.blocked) card.append(el("span", "blocked", "Blocked by a guardrail"));
    return card;
  }));
}

// ---------------------------------------------------------------- events

$("login-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  $("login-error").textContent = "";
  try {
    await api("login", { method: "POST", body: { password: $("password").value } });
    $("password").value = "";
    await showApp();
  } catch (e) {
    $("login-error").textContent = e.message;
  }
});

$("logout").addEventListener("click", async () => { await api("logout", { method: "POST" }); showLogin(); });
$("search").addEventListener("input", renderMenu);
$("category").addEventListener("change", renderMenu);
$("refresh").addEventListener("click", loadChats);

document.querySelectorAll(".tab").forEach((tab) => tab.addEventListener("click", () => {
  document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("active", t === tab));
  $("menu-view").classList.toggle("hidden", tab.dataset.view !== "menu");
  $("chats-view").classList.toggle("hidden", tab.dataset.view !== "chats");
  (tab.dataset.view === "menu" ? loadMenu : loadChats)().catch(() => {});
}));

showApp().catch(() => {});  // shows the login form when there is no valid session
