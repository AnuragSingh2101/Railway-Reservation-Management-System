const API_BASE = window.location.pathname.startsWith("/ui/") ? "" : "http://127.0.0.1:8000";

function getToken() {
  return sessionStorage.getItem("rrs_token");
}

function getUser() {
  try {
    return JSON.parse(sessionStorage.getItem("rrs_user") || "null");
  } catch {
    return null;
  }
}

function setAuth(token, user) {
  clearAuth();
  sessionStorage.setItem("rrs_token", token);
  if (user) sessionStorage.setItem("rrs_user", JSON.stringify(user));
}

function clearAuth() {
  sessionStorage.removeItem("last_booking");
  localStorage.removeItem("rrs_token");
  localStorage.removeItem("rrs_user");
  sessionStorage.removeItem("rrs_token");
  sessionStorage.removeItem("rrs_user");
}

async function apiFetch(path, options = {}) {
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {}),
  };
  const token = getToken();
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  let res;
  try {
    res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  } catch (error) {
    if (error.name === "AbortError") throw error;
    throw new Error("Cannot reach the reservation server. Check your connection and try again.");
  }
  let data = null;
  try {
    data = await res.json();
  } catch {
    data = null;
  }
  if (res.status === 401 && token && !path.startsWith("/api/auth/")) {
    clearAuth();
    renderNavbar(location.pathname.includes("/pages/") ? "../" : "");
    throw new Error("Session expired. Please log in again.");
  }
  if (!res.ok) {
    if (Array.isArray(data?.detail)) {
      throw new Error(data.detail.map(e => e.loc.slice(1).join(" ") + ": " + e.msg).join(". "));
    }
    const msg = (data && (data.detail || data.message)) || `Request failed (${res.status})`;
    throw new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
  }
  return data;
}

function showAlert(containerId, message, type = "info") {
  const el = document.getElementById(containerId);
  if (!el) return;
  el.setAttribute("role", type === "error" ? "alert" : "status");
  el.innerHTML = `<div class="alert alert-${type}">${escapeHtml(message)}</div>`;
}

function clearAlert(containerId) {
  const el = document.getElementById(containerId);
  if (el) el.innerHTML = "";
}

function escapeHtml(str) {
  if (str === null || str === undefined) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function renderNavbar(activePrefix = "") {
  const nav = document.getElementById("nav-links");
  if (!nav) return;
  const user = getUser();
  const token = getToken();
  const base = activePrefix;
  let html = `
    <a href="${base}index.html">Home</a>
    <a href="${base}pages/search.html">Search Trains</a>
    <a href="${base}pages/pnr.html">PNR Enquiry</a>
  `;
  if (token) {
    html += `<a href="${base}pages/my-bookings.html">My Bookings</a>`;
    html += `<a href="${base}pages/profile.html">Profile</a>`;
    if (user && user.role === "admin") {
      html += `<a href="${base}pages/admin.html">Admin</a>`;
    }
    html += `<a href="#" id="logout-link">Logout${user && user.name ? ` (${escapeHtml(user.name)})` : ""}</a>`;
  } else {
    html += `
      <a href="${base}pages/login.html">Login</a>
      <a href="${base}pages/register.html">Register</a>
    `;
  }
  nav.innerHTML = html;
  const logout = document.getElementById("logout-link");
  if (logout) {
    logout.addEventListener("click", (e) => {
      e.preventDefault();
      clearAuth();
      window.location.href = `${base}index.html`;
    });
  }
}

// Only route context may cross the login boundary. Never accept a redirect URL.
function bookingAfterLogin() {
  const params = new URLSearchParams(location.search);
  if (!/^[1-9]\d*$/.test(params.get("train_id"))) return "";
  const fields = new URLSearchParams();
  for (const key of ["train_id", "source", "destination", "journey_date", "travel_class"]) {
    if (params.has(key)) fields.set(key, params.get(key));
  }
  return "?" + fields.toString();
}

function getQueryParam(name) {
  const params = new URLSearchParams(window.location.search);
  return params.get(name);
}

const CLASS_FARES = {
  "Sleeper": 200,
  "3AC": 400,
  "2AC": 600,
  "1AC": 1000,
  "Chair Car": 250,
};

function attachStationAutocomplete(inputId) {
  const input = document.getElementById(inputId);
  if (!input) return;
  const listId = `${inputId}-suggestions`;
  let datalist = document.getElementById(listId);
  if (!datalist) {
    datalist = document.createElement("datalist");
    datalist.id = listId;
    document.body.appendChild(datalist);
  }
  input.setAttribute("list", listId);
  input.setAttribute("autocomplete", "off");
  let timer;
  let controller;
  input.addEventListener("input", () => {
    clearTimeout(timer);
    const q = input.value.trim();
    if (q.length < 2) {
      datalist.replaceChildren();
      return;
    }
    timer = setTimeout(async () => {
      controller?.abort();
      controller = new AbortController();
      try {
        const items = await apiFetch(`/api/stations/suggest?q=${encodeURIComponent(q)}&limit=10`, { signal: controller.signal });
        datalist.replaceChildren(...items.map((s) => {
          const opt = document.createElement("option");
          opt.value = s.station_code;
          opt.label = `${s.station_code} - ${s.station_name}`;
          return opt;
        }));
      } catch {
        // Ignore transient autocomplete failures.
      }
    }, 180);
  });
}

document.addEventListener("DOMContentLoaded", () => {
  const now = new Date();
  const today = new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  for (const input of document.querySelectorAll('input[type="date"]')) input.min = today;
  for (const el of document.querySelectorAll(".loading, #pnr-result, #results-area, #avail-result, #schedule-area")) {
    el.setAttribute("aria-live", "polite");
  }
});
