(function () {
  "use strict";

  /* ================= pure logic (also tested with Node) ================= */

  function initials(name) {
    var parts = String(name).trim().split(/\s+/).filter(Boolean);
    if (!parts.length) { return "?"; }
    if (parts.length === 1) { return parts[0].charAt(0).toUpperCase(); }
    return (parts[0].charAt(0) + parts[parts.length - 1].charAt(0)).toUpperCase();
  }

  function summarize(members) {
    var total = members.length;
    var available = members.filter(function (m) { return m.available; }).length;
    return {
      total: total,
      available: available,
      unavailable: total - available,
      percent: total ? Math.round((available / total) * 100) : 0
    };
  }

  function filterMembers(members, filter, query) {
    var q = String(query || "").trim().toLowerCase();
    return members.filter(function (m) {
      if (filter === "available" && !m.available) { return false; }
      if (filter === "unavailable" && m.available) { return false; }
      if (!q) { return true; }
      return m.name.toLowerCase().indexOf(q) !== -1 || m.role.toLowerCase().indexOf(q) !== -1;
    });
  }

  /* The member is changed ONLY after the server confirms. On any failure the
     list is left exactly as it was, so a wrong state can never stay on screen. */
  function confirmToggle(members, id, desired, patch) {
    return patch(id, desired).then(function (updated) {
      var member = members.find(function (m) { return m.id === id; });
      if (member) { member.available = updated.available === true; }
      return { ok: true, member: updated };
    }, function (error) {
      return { ok: false, error: error };
    });
  }

  if (typeof module !== "undefined" && module.exports) {
    module.exports = {
      initials: initials, summarize: summarize,
      filterMembers: filterMembers, confirmToggle: confirmToggle
    };
  }
  if (typeof document === "undefined") { return; }

  /* ============================== browser UI ============================== */

  var grid = document.getElementById("grid");
  var emptyEl = document.getElementById("empty");
  var searchEl = document.getElementById("search");
  var toastsEl = document.getElementById("toasts");
  var members = [];
  var filter = "all";
  var query = "";
  var pending = 0;       // toggles waiting for the server
  var loaded = false;
  var THEME_KEY = "teamTheme";

  function $(id) { return document.getElementById(id); }

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) { node.className = className; }
    if (text !== undefined) { node.textContent = text; } // never parsed as HTML
    return node;
  }

  /* ---------- theme ---------- */
  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    $("theme-toggle").textContent = theme === "dark" ? "Light mode" : "Dark mode";
  }
  (function initTheme() {
    var saved = null;
    try { saved = localStorage.getItem(THEME_KEY); } catch (e) { /* storage unavailable */ }
    var prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
    applyTheme(saved || (prefersDark ? "dark" : "light"));
  })();
  $("theme-toggle").addEventListener("click", function () {
    var next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
    applyTheme(next);
    try { localStorage.setItem(THEME_KEY, next); } catch (e) { /* ignore */ }
  });

  /* ---------- toasts ---------- */
  function toast(message, kind) {
    var node = el("div", "toast " + (kind || ""), message);
    toastsEl.appendChild(node);
    setTimeout(function () { node.remove(); }, kind === "error" ? 5000 : 2200);
  }

  /* ---------- summary at the top ---------- */
  function updateSummary() {
    var s = summarize(members);
    $("headline").textContent = s.total
      ? s.available + " of " + s.total + " team members available"
      : "No team members yet";
    $("stat-available").textContent = s.available;
    $("stat-unavailable").textContent = s.unavailable;
    $("stat-percent").textContent = s.percent + "%";
    $("bar-fill").style.width = s.percent + "%";
    $("count-all").textContent = s.total;
    $("count-available").textContent = s.available;
    $("count-unavailable").textContent = s.unavailable;
  }

  /* ---------- cards ---------- */
  function setCardState(card, member) {
    card.classList.toggle("is-available", member.available);
    card.querySelector(".status-text").textContent = member.available ? "Available" : "Unavailable";
  }

  function setPending(card, input, on) {
    card.classList.toggle("pending", on);
    input.disabled = on;
    pending += on ? 1 : -1;
  }

  function patchMember(id, available) {
    return fetch("/members/" + id, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ available: available })
    }).then(function (res) {
      return res.json().catch(function () { return {}; }).then(function (data) {
        if (!res.ok) { throw new Error(data.error || "The server could not save this change."); }
        return data;
      });
    }, function () {
      throw new Error("Could not reach the server. Nothing was changed.");
    });
  }

  function onToggle(member, card, input) {
    var desired = input.checked;
    setPending(card, input, true);
    confirmToggle(members, member.id, desired, patchMember).then(function (result) {
      setPending(card, input, false);
      if (result.ok) {
        updateSummary();
        var shown = filterMembers(members, filter, query).some(function (m) { return m.id === member.id; });
        if (shown) {
          setCardState(card, result.member);
          input.checked = result.member.available;
        } else {
          renderGrid(); // the card no longer matches the filter
        }
        toast(member.name + " is now " + (result.member.available ? "available" : "unavailable"), "success");
      } else {
        input.checked = !desired;            // switch the toggle back
        setCardState(card, member);          // card colour was never changed
        card.classList.remove("shake");
        void card.offsetWidth;               // restart the animation
        card.classList.add("shake");
        toast(result.error.message, "error");
      }
    });
  }

  function buildCard(member) {
    var card = el("article", "card");
    card.setAttribute("data-id", member.id);

    var avatar = el("div", "avatar avatar-" + (member.id % 8), initials(member.name));
    avatar.setAttribute("aria-hidden", "true");

    var info = el("div", "info");
    info.appendChild(el("h2", "name", member.name));
    info.appendChild(el("p", "role", member.role));
    var status = el("span", "status");
    status.appendChild(el("span", "dot"));
    status.appendChild(el("span", "status-text"));
    info.appendChild(status);

    var label = el("label", "switch");
    var input = document.createElement("input");
    input.type = "checkbox";
    input.setAttribute("role", "switch");
    input.setAttribute("aria-label", "Available: " + member.name);
    input.checked = member.available;
    input.addEventListener("change", function () { onToggle(member, card, input); });
    label.appendChild(input);
    label.appendChild(el("span", "slider"));

    card.appendChild(avatar);
    card.appendChild(info);
    card.appendChild(label);
    card.appendChild(el("span", "spinner"));
    setCardState(card, member);
    return card;
  }

  function renderGrid() {
    var visible = filterMembers(members, filter, query);
    grid.textContent = "";
    visible.forEach(function (m) { grid.appendChild(buildCard(m)); });
    emptyEl.classList.toggle("hidden", visible.length > 0 || !members.length);
  }

  function renderAll() { updateSummary(); renderGrid(); }

  /* ---------- filters + search ---------- */
  $("filters").addEventListener("click", function (event) {
    var button = event.target.closest("[data-filter]");
    if (!button) { return; }
    filter = button.getAttribute("data-filter");
    Array.prototype.forEach.call($("filters").querySelectorAll(".pill"), function (pill) {
      var active = pill === button;
      pill.classList.toggle("is-active", active);
      pill.setAttribute("aria-pressed", active ? "true" : "false");
    });
    renderGrid();
  });
  searchEl.addEventListener("input", function () { query = searchEl.value; renderGrid(); });

  /* ---------- loading from the server ---------- */
  function showLoadError() {
    grid.textContent = "";
    var box = el("div", "empty");
    box.style.gridColumn = "1 / -1";
    box.appendChild(el("p", "", "We couldn't load the team. Please check the connection."));
    var retry = el("button", "retry-btn", "Try again");
    retry.type = "button";
    retry.addEventListener("click", function () { load(); });
    box.appendChild(retry);
    grid.appendChild(box);
    $("headline").textContent = "Team unavailable right now";
  }

  function load() {
    return fetch("/members", { cache: "no-store" })
      .then(function (res) {
        if (!res.ok) { throw new Error("load failed"); }
        return res.json();
      })
      .then(function (data) {
        // Skip a refresh that changes nothing, and never refresh while a toggle is in flight.
        if (loaded && (pending > 0 || JSON.stringify(data) === JSON.stringify(members))) { return; }
        members = data;
        loaded = true;
        renderAll();
      })
      .catch(function () {
        if (!loaded) { showLoadError(); }
      });
  }

  load();
  // Pick up changes made by other people
  setInterval(function () {
    if (loaded && pending === 0 && !document.hidden) { load(); }
  }, 10000);
})();
