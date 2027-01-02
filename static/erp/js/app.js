// Mehran Prints ERP – progressive enhancements (vanilla JS, no framework)
(function () {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const el = (tag, cls, html) => { const e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; };
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const pad = (n) => String(n).padStart(2, "0");
  const iso = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;

  // ------------------------------------------------------------ live clock
  const fmtT = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit" });
  const fmtD = new Intl.DateTimeFormat("en-GB", { weekday: "long", day: "numeric", month: "long" });
  function tick() {
    const now = new Date();
    $$("[data-clock]").forEach((e) => (e.textContent = fmtT.format(now)));
    $$("[data-date]").forEach((e) => (e.textContent = fmtD.format(now)));
  }
  tick(); setInterval(tick, 15000);

  // ------------------------------------------------------------ number pad
  function initNumpad(pad) {
    pad.addEventListener("click", (e) => {
      const input = document.getElementById(pad.dataset.for); // looked up each time: one pad can serve many rows
      const b = e.target.closest("button");
      if (!b || !input) return;
      e.preventDefault();
      const k = b.dataset.k, max = +(input.getAttribute("maxlength") || 7), dec = "decimal" in pad.dataset;
      let v = input.value.replace(dec ? /[^\d.]/g : /\D/g, "");
      if (k === "back") v = v.slice(0, -1);
      else if (k === "clear") v = "";
      else if (k.startsWith("+")) v = String(+((parseFloat(v || "0") + parseFloat(k.slice(1))).toFixed(3)));
      else if (k === ".") { if (dec && !v.includes(".")) v = (v || "0") + "."; }
      else if (dec && v.includes(".") && v.split(".")[1].length >= 3) { /* 3 decimals is enough (grams) */ }
      else if (v.length < max) v = v === "0" ? k : v + k;
      input.value = v;
      input.dispatchEvent(new Event("input", { bubbles: true }));
    });
  }

  // ------------------------------------------------------------ instant "＋ Add new" (any list, never leave the screen)
  const meta = (n) => { const m = document.querySelector(`meta[name="${n}"]`); return m ? m.content : ""; };
  const MAT_KINDS = [["ink", "Ink / colour"], ["chemical", "Chemical"], ["emulsion", "Emulsion"], ["mesh", "Mesh & frames"], ["paper", "Paper"],
    ["film", "Film / foil"], ["packaging", "Packaging"], ["spare", "Spare parts"], ["other", "Other"]];
  const MAT_UNITS = ["kg", "litre", "piece", "roll", "metre", "sheet", "packet", "box"];
  const QUICK = {
    customer: { title: "New customer", ur: "نیا کسٹمر", fields: [["name", "Customer / company name", "نام"], ["city", "City", "شہر"], ["contact", "Contact person", "رابطہ"], ["phone", "WhatsApp number", "واٹس ایپ", "tel"]] },
    vendor: { title: "New vendor", ur: "نیا وینڈر", fields: [["name", "Vendor / shop name", "نام"], ["city", "City", "شہر"], ["contact", "Contact person", "رابطہ"], ["phone", "Phone", "فون", "tel"]] },
    material: { title: "New material", ur: "نیا مال", fields: [["name", "Material name", "نام"], ["urdu", "Urdu name (optional)", "اردو نام"], ["kind", "Type", "قسم", MAT_KINDS], ["unit", "Counted in", "اکائی", MAT_UNITS.map((u) => [u, u])]] },
    product: { title: "New product", ur: "نئی پروڈکٹ", fields: [["name", "Product name", "نام"]] },
    technique: { title: "New print type", ur: "نئی پرنٹنگ", fields: [["name", "Print type / technique", "نام"]] },
    expense_category: { title: "New expense type", ur: "نیا خرچہ", fields: [["name", "Spent on (e.g. Generator repair)", "نام"], ["urdu", "Urdu name (optional)", "اردو نام"]] },
  };
  // quickAdd("customer", "Ahmed") → Promise of the saved record ({id, text, …}) or null if cancelled
  function quickAdd(kind, name, preset) {
    const spec = QUICK[kind];
    return new Promise((resolve) => {
      const back = el("div", "qa-back");
      const box = el("div", "qa-box", `<h2>＋ ${esc(spec.title)} <span class="urdu">${spec.ur}</span></h2>` +
        spec.fields.map(([k, label, ur, type], i) => `<div class="field"><label for="qa-${k}">${esc(label)}${i ? "" : " *"} <span class="urdu">${ur}</span></label>` +
          (Array.isArray(type)
            ? `<select class="kin" id="qa-${k}" name="${k}">${type.map(([v, t]) => `<option value="${v}">${esc(t)}</option>`).join("")}</select>`
            : `<input class="kin" id="qa-${k}" name="${k}" autocomplete="off" ${type === "tel" ? 'inputmode="tel"' : ""}>`) + `</div>`).join("") +
        `<p class="qa-err" hidden></p><div class="qa-actions"><button type="button" class="btn qa-cancel">Cancel</button><button type="button" class="btn primary qa-save">✓ Add &amp; select</button></div>`);
      back.appendChild(box); document.body.appendChild(back);
      const inp = (k) => box.querySelector(`[name="${k}"]`);
      inp("name").value = name || "";
      Object.entries(preset || {}).forEach(([k, v]) => { if (inp(k) && v) inp(k).value = v; });
      const err = $(".qa-err", box), save = $(".qa-save", box);
      const done = (v) => { back.remove(); resolve(v); };
      function submit() {
        const fd = new FormData();
        $$("input, select", box).forEach((i) => fd.append(i.name, i.value));
        if (!fd.get("name").trim()) { err.hidden = false; err.textContent = "Type a name first · نام لکھیں"; inp("name").focus(); return; }
        save.disabled = true; save.textContent = "Saving…";
        fetch(meta("quick-url").replace("KIND", kind), { method: "POST", body: fd, headers: { "X-CSRFToken": meta("csrf") }, credentials: "same-origin" })
          .then((r) => r.json().then((j) => (r.ok ? j : Promise.reject(j.error || "Could not save"))))
          .then(done)
          .catch((e) => { err.hidden = false; err.textContent = typeof e === "string" ? e : "No connection – try again"; save.disabled = false; save.innerHTML = "✓ Add &amp; select"; });
      }
      save.addEventListener("click", submit);
      $(".qa-cancel", box).addEventListener("click", () => done(null));
      back.addEventListener("click", (e) => { if (e.target === back) done(null); });
      box.addEventListener("keydown", (e) => {
        if (e.key === "Enter") { e.preventDefault(); submit(); }
        else if (e.key === "Escape") done(null);
      });
      setTimeout(() => { const n = inp("name"); n.focus(); n.setSelectionRange(n.value.length, n.value.length); }, 30);
    });
  }
  window.mpQuickAdd = quickAdd;

  // tile groups: <div class="choices" data-quick="product" data-field="product"> gets a "＋ Add" tile
  function initQuickChoices(box) {
    if (box.dataset.ready || !QUICK[box.dataset.quick]) return; box.dataset.ready = 1;
    const kind = box.dataset.quick, field = box.dataset.field;
    const img = $("img", box), size = img ? img.getAttribute("width") || 44 : 44;
    const add = el("label", "choice qa-tile", `<span><i class="qa-plus">＋</i>Add new<small class="urdu">${QUICK[kind].ur}</small></span>`);
    box.appendChild(add);
    add.addEventListener("click", (e) => {
      e.preventDefault();
      quickAdd(kind, "").then((r) => {
        if (!r) return;
        let radio = $$(`input[name="${field}"]`, box).find((i) => i.value === String(r.id));
        if (!radio) {
          const lab = el("label", "choice", `<input type="radio" name="${esc(field)}" value="${esc(r.id)}"><span><img class="ico" src="${esc(r.icon)}" alt="" width="${size}" height="${size}">${esc(r.text)}${r.urdu ? `<small class="urdu">${esc(r.urdu)}</small>` : ""}</span>`);
          add.before(lab); radio = $("input", lab);
        }
        radio.checked = true;
        radio.dispatchEvent(new Event("change", { bubbles: true }));
      });
    });
  }

  // ------------------------------------------------------------ searchable dropdown
  // <select class="combo" data-placeholder="…" [data-quick="customer"] [data-allow-new="new_customer"] [data-autosubmit]>
  function initCombo(sel) {
    if (sel.dataset.ready) return; sel.dataset.ready = 1;
    const wrap = el("div", "combo-wrap");
    sel.parentNode.insertBefore(wrap, sel); wrap.appendChild(sel);
    sel.classList.add("combo-native");
    const quick = QUICK[sel.dataset.quick] ? sel.dataset.quick : "";
    const newName = sel.dataset.allowNew, newLabel = sel.dataset.newLabel || "customer";
    let newInput = null;
    if (newName) { newInput = el("input"); newInput.type = "hidden"; newInput.name = newName; wrap.appendChild(newInput); }
    const btn = el("button", "combo-btn"); btn.type = "button";
    const panel = el("div", "combo-panel");
    const search = el("input", "combo-search"); search.type = "search"; search.placeholder = sel.dataset.placeholder || "Search…"; search.autocomplete = "off";
    const list = el("div", "combo-list");
    panel.append(search, list); wrap.append(btn, panel);
    const opts = () => Array.from(sel.options);
    const avatar = (o) => o.dataset.initials ? `<i class="cav" style="background:${esc(o.dataset.color || "#2f8cff")}">${esc(o.dataset.initials)}</i>` : "";
    let active = 0;

    function paintBtn() {
      if (newInput && newInput.value) {
        btn.innerHTML = `<i class="cav new">＋</i><span class="cl"><b>${esc(newInput.value)}</b><small>New ${esc(newLabel)} – will be saved</small></span><span class="chev">▾</span>`;
        return;
      }
      const o = sel.options[sel.selectedIndex];
      btn.innerHTML = o && (o.value || o.text)
        ? `${avatar(o)}<span class="cl"><b>${esc(o.text)}</b>${o.dataset.sub ? `<small>${esc(o.dataset.sub)}</small>` : ""}</span><span class="chev">▾</span>`
        : `<span class="cl ph">${esc(sel.dataset.placeholder || "Select…")}</span><span class="chev">▾</span>`;
    }
    function render() {
      const q = search.value.trim().toLowerCase();
      list.innerHTML = "";
      const hits = opts().filter((o) => (o.value || o.text.trim()) && (!q || (o.text + " " + (o.dataset.sub || "")).toLowerCase().includes(q)));
      hits.forEach((o, i) => {
        const it = el("div", "combo-item" + (o.selected && o.value ? " sel" : ""), `${avatar(o)}<span class="cl"><b>${esc(o.text)}</b>${o.dataset.sub ? `<small>${esc(o.dataset.sub)}</small>` : ""}</span>`);
        it.addEventListener("click", () => choose(o));
        list.appendChild(it);
      });
      if (quick && !(q && opts().some((o) => o.text.toLowerCase() === q))) {
        const typed = search.value.trim();
        const it = el("div", "combo-item add", `<i class="cav new">＋</i><span class="cl"><b>${typed ? `Add “${esc(typed)}”` : esc("Add new " + QUICK[quick].title.replace(/^New /, ""))}</b><small>Create it right here · ${QUICK[quick].ur}</small></span>`);
        it.addEventListener("click", () => {
          close();
          quickAdd(quick, typed).then((r) => {
            if (!r) return btn.focus();
            let o = opts().find((x) => x.value === String(r.id));
            if (!o) {
              o = new Option(r.text, r.id);
              if (r.initials) o.dataset.initials = r.initials;
              if (r.color) o.dataset.color = r.color;
              if (r.sub) o.dataset.sub = r.sub;
              sel.add(o);
            }
            choose(o);
          });
        });
        if (typed) list.appendChild(it); else list.prepend(it);
      } else if (newInput && q && !opts().some((o) => o.text.toLowerCase() === q)) {
        const it = el("div", "combo-item add", `<i class="cav new">＋</i><span class="cl"><b>Add “${esc(search.value.trim())}”</b><small>as ${esc(newLabel)}</small></span>`);
        it.addEventListener("click", () => chooseNew(search.value.trim()));
        list.appendChild(it);
      }
      if (!list.children.length) list.appendChild(el("div", "combo-empty", "No match – try another spelling"));
      active = quick && !q && list.children.length > 1 ? 1 : 0; mark(); // Enter still picks a real entry first
    }
    function mark() { $$(".combo-item", list).forEach((it, i) => it.classList.toggle("act", i === active)); }
    function open(initial) {
      wrap.classList.add("open"); search.value = typeof initial === "string" ? initial : ""; render();
      search.focus(); setTimeout(() => search.focus(), 30); // focus now so the next typed letters land in the search
    }
    function close() { wrap.classList.remove("open"); }
    function choose(o) {
      sel.value = o.value; if (newInput) newInput.value = "";
      paintBtn(); close(); wrap.classList.remove("invalid");
      sel.dispatchEvent(new Event("change", { bubbles: true }));
      if (sel.hasAttribute("data-autosubmit")) sel.form.submit();
    }
    function chooseNew(name) { sel.value = ""; newInput.value = name; paintBtn(); close(); wrap.classList.remove("invalid"); }
    btn.addEventListener("click", () => (wrap.classList.contains("open") ? close() : open()));
    search.addEventListener("input", render);
    btn.addEventListener("keydown", (e) => { // typing on the closed dropdown starts a search
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      if (e.key.length === 1 && e.key !== " ") { e.preventDefault(); if (wrap.classList.contains("open")) { search.value += e.key; render(); search.focus(); } else open(e.key); }
      else if (e.key === "ArrowDown") { e.preventDefault(); open(); }
    });
    search.addEventListener("keydown", (e) => {
      const items = $$(".combo-item", list);
      if (e.key === "ArrowDown") { active = Math.min(active + 1, items.length - 1); mark(); e.preventDefault(); }
      else if (e.key === "ArrowUp") { active = Math.max(active - 1, 0); mark(); e.preventDefault(); }
      else if (e.key === "Enter") { e.preventDefault(); items[active] && items[active].click(); }
      else if (e.key === "Escape") { close(); btn.focus(); }
    });
    document.addEventListener("click", (e) => { if (!wrap.contains(e.target)) close(); });
    if (sel.required && sel.form) {
      sel.required = false; // hidden selects can't show native errors – validate ourselves
      sel.form.addEventListener("submit", (e) => {
        if (!sel.value && !(newInput && newInput.value)) { e.preventDefault(); wrap.classList.add("invalid"); wrap.scrollIntoView({ block: "center" }); open(); }
      });
    }
    paintBtn();
  }

  // ------------------------------------------------------------ calendar date picker
  // <input type="hidden" name="due_date" data-datepicker [data-min="today"]>
  const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
  const fmtLong = new Intl.DateTimeFormat("en-GB", { weekday: "short", day: "numeric", month: "long", year: "numeric" });
  function initDate(input) {
    if (input.dataset.ready) return; input.dataset.ready = 1;
    const wrap = el("div", "date-wrap");
    input.parentNode.insertBefore(wrap, input); wrap.appendChild(input);
    const btn = el("button", "date-btn"); btn.type = "button";
    const pop = el("div", "cal");
    wrap.append(btn, pop);
    const today = new Date(); today.setHours(0, 0, 0, 0);
    const min = input.dataset.min === "today" ? today : null;
    const max = input.dataset.max === "today" ? today : null; // money already spent / received: no future dates
    let view = input.value ? new Date(input.value + "T00:00") : new Date(today);
    view.setDate(1);

    function paint() {
      btn.innerHTML = input.value
        ? `<span class="ci">📅</span><span><b>${fmtLong.format(new Date(input.value + "T00:00"))}</b><small>${rel(new Date(input.value + "T00:00"))}</small></span>`
        : `<span class="ci">📅</span><span class="ph">Tap to pick a date · <span class="urdu">تاریخ منتخب کریں</span></span>`;
    }
    function rel(d) { const n = Math.round((d - today) / 864e5); return n === 0 ? "today" : n > 0 ? `in ${n} day${n > 1 ? "s" : ""}` : `${-n} day${n < -1 ? "s" : ""} ago`; }
    function set(d) { input.value = d ? iso(d) : ""; paint(); wrap.classList.remove("open"); input.dispatchEvent(new Event("change", { bubbles: true })); }
    function render() {
      const y = view.getFullYear(), m = view.getMonth();
      const first = (new Date(y, m, 1).getDay() + 6) % 7; // Monday first
      const days = new Date(y, m + 1, 0).getDate();
      let html = `<div class="cal-h"><button type="button" data-nav="-1">‹</button><b>${MONTHS[m]} ${y}</b><button type="button" data-nav="1">›</button></div>
        <div class="cal-quick">${max
          ? [[0, "Today"], [-1, "Yesterday"], [-2, "2 days ago"]].map(([n, l]) => `<button type="button" data-add="${n}">${l}</button>`).join("")
          : [7, 14, 21, 30].map((n) => `<button type="button" data-add="${n}">+${n === 30 ? "1 month" : n / 7 + " week" + (n > 7 ? "s" : "")}</button>`).join("")}${input.dataset.required ? "" : "<button type=\"button\" data-clear>Clear</button>"}</div>
        <div class="cal-g">${["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"].map((d) => `<span class="wd">${d}</span>`).join("")}`;
      for (let i = 0; i < first; i++) html += "<span></span>";
      for (let d = 1; d <= days; d++) {
        const dt = new Date(y, m, d);
        const cls = [iso(dt) === iso(today) ? "today" : "", input.value === iso(dt) ? "on" : "", dt.getDay() === 0 ? "sun" : ""].join(" ");
        html += `<button type="button" class="${cls}" data-day="${d}" ${(min && dt < min) || (max && dt > max) ? "disabled" : ""}>${d}</button>`;
      }
      pop.innerHTML = html + "</div>";
    }
    pop.addEventListener("click", (e) => {
      const b = e.target.closest("button"); if (!b) return;
      if (b.dataset.nav) { view.setMonth(view.getMonth() + +b.dataset.nav); render(); }
      else if (b.dataset.day) set(new Date(view.getFullYear(), view.getMonth(), +b.dataset.day));
      else if (b.dataset.add) { const d = new Date(today); d.setDate(d.getDate() + +b.dataset.add); set(d); }
      else if ("clear" in b.dataset) set(null);
    });
    btn.addEventListener("click", () => { wrap.classList.toggle("open"); render(); });
    document.addEventListener("click", (e) => { if (!wrap.contains(e.target)) wrap.classList.remove("open"); });
    input._set = (v) => { input.value = v; if (v) { view = new Date(v + "T00:00"); view.setDate(1); } paint(); };
    paint();
  }

  // ------------------------------------------------------------ time picker (big hour / minute buttons)
  // <input type="hidden" name="end_time" data-timepicker data-role="start|end" value="14:30">
  const t12 = (hh, mm) => `${(hh % 12) || 12}:${pad(mm)} ${hh < 12 ? "AM" : "PM"}`;
  const HOURS = [...Array(24).keys()].map((i) => (i + 6) % 24); // working day order: 6 AM … 5 AM
  function parseTyped(txt) {
    const t = txt.toLowerCase().replace(/\s+/g, "");
    const m = t.match(/^(\d{1,2}):?(\d{2})?(a|p|am|pm)?$/);
    if (!m) return null;
    let hh = +m[1], mm = +(m[2] || 0);
    if (m[3] && hh <= 12) hh = (hh % 12) + (m[3][0] === "p" ? 12 : 0);
    return hh < 24 && mm < 60 ? `${pad(hh)}:${pad(mm)}` : null;
  }
  function initTime(input) {
    if (input.dataset.ready) return; input.dataset.ready = 1;
    const wrap = el("div", "date-wrap time-wrap");
    input.parentNode.insertBefore(wrap, input); wrap.appendChild(input);
    const btn = el("button", "date-btn"); btn.type = "button";
    const pop = el("div", "cal tp");
    wrap.append(btn, pop);
    let typed = "", typedAt = 0;
    const parts = () => (input.value || "00:00").split(":").map(Number);
    function paint(note) {
      const [hh, mm] = parts();
      btn.innerHTML = note
        ? `<span class="ci">⌨️</span><span><b>${esc(note)}</b><small>type e.g. 1430 or 2:30p, then Enter</small></span>`
        : input.value ? `<span class="ci">🕒</span><span><b>${t12(hh, mm)}</b><small>${input.dataset.hint || "&nbsp;"}</small></span>`
          : `<span class="ci">🕒</span><span class="ph">Tap to pick a time · <span class="urdu">وقت منتخب کریں</span></span>`;
    }
    function set(v, close) {
      input.value = v; paint();
      if (close) wrap.classList.remove("open"); else render();
      input.dispatchEvent(new Event("change", { bubbles: true }));
    }
    function render() {
      const [hh, mm] = parts();
      const chips = (input._chips ? input._chips() : []).map(([l, v], i) => `<button type="button" data-chip="${i}">${esc(l)}</button>`).join("");
      pop.innerHTML = `${chips ? `<div class="cal-quick">${chips}</div>` : ""}
        <div class="tp-h">Hour <span class="urdu">گھنٹہ</span></div>
        <div class="tp-g hrs">${HOURS.map((h) => `<button type="button" data-h="${h}" class="${h === hh ? "on" : ""} ${h >= 19 || h < 6 ? "night" : ""}">${(h % 12) || 12}<small>${h < 12 ? "AM" : "PM"}</small></button>`).join("")}</div>
        <div class="tp-h">Minutes <span class="urdu">منٹ</span></div>
        <div class="tp-g mins">${[...Array(12).keys()].map((i) => i * 5).map((m) => `<button type="button" data-m="${m}" class="${m === mm ? "on" : ""}">:${pad(m)}</button>`).join("")}</div>`;
    }
    pop.addEventListener("click", (e) => {
      const b = e.target.closest("button"); if (!b) return;
      const [hh, mm] = parts();
      if (b.dataset.h) set(`${pad(+b.dataset.h)}:${pad(mm)}`, false);
      else if (b.dataset.m) set(`${pad(hh)}:${pad(+b.dataset.m)}`, true);
      else if (b.dataset.chip) { const c = input._chips()[+b.dataset.chip]; c[2] ? c[2]() : set(c[1], true); wrap.classList.remove("open"); }
    });
    btn.addEventListener("click", () => { wrap.classList.toggle("open"); render(); });
    btn.addEventListener("keydown", (e) => { // physical keyboard: type 1430 / 2:30p and press Enter
      if (/^[0-9:apmAPM ]$/.test(e.key)) {
        if (Date.now() - typedAt > 2500) typed = "";
        typed += e.key; typedAt = Date.now(); paint(typed); e.preventDefault();
        if (/^\d{4}$/.test(typed)) { const v = parseTyped(typed); typed = ""; v ? set(v, true) : paint(); }
      } else if (e.key === "Enter" && typed) { const v = parseTyped(typed); typed = ""; v ? set(v, true) : paint(); e.preventDefault(); }
      else if (e.key === "Escape") { typed = ""; paint(); wrap.classList.remove("open"); }
    });
    document.addEventListener("click", (e) => { if (!wrap.contains(e.target)) wrap.classList.remove("open"); });
    input._set = (v) => { input.value = v; paint(); };
    input._paint = paint;
    paint();
  }

  // ------------------------------------------------------------ store: tap material tiles → lines with amounts
  const ml = document.getElementById("matLines");
  if (ml) {
    const form = ml.closest("form"), list = $(".ml-list", ml), empty = $(".ml-empty", ml);
    const tpl = document.getElementById("lineTpl"), numpad = $(".numpad", form);
    const tiles = $$(".mat-tile:not(.qa-tile)", form), checkStock = !!ml.dataset.checkStock;
    let n = 0;
    const tileFor = (id) => tiles.find((t) => t.dataset.id === String(id));
    function focusRow(row) {
      $$(".ml-row", list).forEach((r) => r.classList.toggle("on", r === row));
      const q = $(".ml-qty", row);
      if (numpad) numpad.dataset.for = q.id;
      q.focus({ preventScroll: true });
    }
    function check(row) {
      const t = tileFor(row.dataset.mat), q = parseFloat($(".ml-qty", row).value || "0"), stock = parseFloat(t.dataset.stock || "0");
      const w = $(".ml-warn", row);
      if (checkStock && q > stock) { w.innerHTML = `⚠ Only ${t.dataset.stock} ${t.dataset.unit} in the store <span class="urdu">اسٹور میں اتنا نہیں</span>`; row.classList.add("bad"); }
      else { w.textContent = ""; row.classList.remove("bad"); }
    }
    function refresh() {
      const rows = $$(".ml-row", list);
      empty.hidden = rows.length > 0;
      tiles.forEach((t) => t.classList.toggle("picked", rows.some((r) => r.dataset.mat === t.dataset.id)));
    }
    function add(t, qty, rate, focus = true) {
      const have = $(`.ml-row[data-mat="${t.dataset.id}"]`, list);
      if (have) { focusRow(have); return; }
      const row = tpl.content.firstElementChild.cloneNode(true);
      row.dataset.mat = t.dataset.id;
      $("input[name=line_mat]", row).value = t.dataset.id;
      $(".ml-ico", row).src = t.dataset.icon;
      $(".ml-name b", row).textContent = t.dataset.name;
      $(".ml-name small", row).innerHTML = `${esc(t.dataset.stock)} ${esc(t.dataset.unit)} in store${t.dataset.urdu ? ` · <span class="urdu">${esc(t.dataset.urdu)}</span>` : ""}`;
      const q = $(".ml-qty", row); q.id = "mlq" + (++n); q.value = qty || "";
      $(".ml-unit", row).textContent = t.dataset.unit;
      const r = $(".ml-rate", row); if (r) r.value = rate || t.dataset.rate || "";
      $(".ml-del", row).addEventListener("click", () => { row.remove(); refresh(); const last = $(".ml-row:last-child", list); if (last) focusRow(last); });
      q.addEventListener("focus", () => focusRow(row));
      q.addEventListener("input", () => check(row));
      row.addEventListener("click", (e) => { if (!e.target.closest(".ml-del, .ml-rate")) focusRow(row); });
      list.appendChild(row); refresh(); check(row);
      if (focus) focusRow(row);
    }
    tiles.forEach((t) => t.addEventListener("click", () => add(t)));
    if (numpad) numpad.addEventListener("click", () => setTimeout(() => { const row = $(".ml-row.on", list); if (row) check(row); }, 0));
    // kind chips + search
    const search = $(".mat-search", form);
    let kind = "";
    const filter = () => {
      const q = (search && search.value || "").trim().toLowerCase();
      tiles.forEach((t) => { t.hidden = (kind && t.dataset.kind !== kind) || (q && !(t.dataset.name.toLowerCase().includes(q) || t.dataset.urdu.includes(q))); });
    };
    $$(".mat-kinds a", form).forEach((a) => a.addEventListener("click", (e) => {
      e.preventDefault(); kind = a.dataset.kind; $$(".mat-kinds a", form).forEach((x) => x.classList.toggle("on", x === a)); filter();
    }));
    if (search) search.addEventListener("input", filter);
    // ＋ New material: create it on the spot and drop it straight into the lines
    const addTile = $("[data-quick-mat]", form);
    if (addTile) addTile.addEventListener("click", () => {
      quickAdd("material", search ? search.value.trim() : "", { kind: kind }).then((r) => {
        if (!r) return;
        let t = tileFor(r.id);
        if (!t) {
          t = el("button", "mat-tile", `<img class="ico" src="${esc(r.icon)}" alt="" width="40" height="40"><b>${esc(r.name)}</b>${r.urdu ? `<small class="urdu">${esc(r.urdu)}</small>` : ""}<em>${esc(r.stock)} ${esc(r.unit)} in store</em><i class="mt-check">✓</i>`);
          t.type = "button";
          Object.assign(t.dataset, { id: r.id, kind: r.kind, name: r.name, urdu: r.urdu || "", unit: r.unit, stock: r.stock, rate: r.rate || "", icon: r.icon });
          addTile.before(t); tiles.push(t);
          t.addEventListener("click", () => add(t));
        }
        if (search) search.value = "";
        kind = ""; $$(".mat-kinds a", form).forEach((x) => x.classList.toggle("on", !x.dataset.kind)); filter();
        add(t);
      });
    });
    // lines kept after a failed save
    try { JSON.parse(document.getElementById("mlInit").textContent || "[]").forEach((r) => { const t = tileFor(r.id); if (t) add(t, r.qty, r.rate, false); }); } catch (e) { /* ignore */ }
    refresh();
    form.addEventListener("submit", (e) => {
      if (!$$(".ml-row", list).length) { e.preventDefault(); empty.classList.add("shake"); setTimeout(() => empty.classList.remove("shake"), 500); }
    });
  }

  // ------------------------------------------------------------ production run window: started → finished
  const runWin = document.getElementById("runWin");
  if (runWin) {
    const f = runWin.closest("form");
    const sd = f.elements.start_date, st = f.elements.start_time, ed = f.elements.end_date, et = f.elements.end_time;
    const qty = f.elements.qty, sum = document.getElementById("rwSum");
    let startTouched = !!document.querySelector(".k-errors");
    const when = (d, t) => (d.value && t.value ? new Date(`${d.value}T${t.value}`) : null);
    const machine = () => f.querySelector("input[name=machine]:checked");
    const fmtDur = (ms) => { const m = Math.round(ms / 6e4), h = Math.floor(m / 60); return h ? `${h} h${m % 60 ? ` ${m % 60} min` : ""}` : `${m} min`; };
    const setWhen = (dI, tI, d) => { dI._set(iso(d)); tI._set(`${pad(d.getHours())}:${pad(d.getMinutes())}`); update(); };
    function rel(d) {
      const today = new Date(); today.setHours(0, 0, 0, 0);
      const day = new Date(d); day.setHours(0, 0, 0, 0);
      const n = Math.round((today - day) / 864e5);
      return n === 0 ? "today" : n === 1 ? "yesterday" : `${n} days ago`;
    }
    function update() {
      const s = when(sd, st), e = when(ed, et), now = new Date();
      st.dataset.hint = s ? rel(s) : ""; et.dataset.hint = e ? (Math.abs(now - e) < 6e5 ? "just now" : rel(e)) : "";
      st._paint && st._paint(); et._paint && et._paint();
      let msg = "", bad = true;
      if (!s || !e) msg = "Pick when the run started and finished";
      else if (e <= s) msg = "⚠ Finish time must be after the start time · ختم ہونے کا وقت شروع کے بعد ہو";
      else if (e - now > 5 * 6e4) msg = "⚠ Finish time is in the future · وقت آگے کا ہے";
      else if (e - s > 24 * 36e5) msg = "⚠ More than 24 hours – log long runs day by day";
      else {
        bad = false;
        const q = +(qty && qty.value || 0);
        msg = `⏱ Ran <b>${fmtDur(e - s)}</b>${q ? ` · ≈ <b>${Math.round(q / ((e - s) / 36e5)).toLocaleString("en-PK")}</b> pcs/hour` : ""} <span class="urdu">کام کا دورانیہ</span>`;
      }
      sum.innerHTML = msg; sum.classList.toggle("bad", bad);
    }
    st._chips = () => {
      const e = when(ed, et) || new Date(), list = [];
      const m = machine();
      if (m && m.dataset.lastEnd) list.push([`When this machine stopped (${t12(...m.dataset.lastEnd.split(":").map(Number))})`, "", () => { setWhen(sd, st, new Date(`${m.dataset.startDate}T${m.dataset.startTime}`)); startTouched = true; }]);
      const eight = new Date(e); eight.setHours(8, 0, 0, 0);
      if (eight < e) list.push(["8:00 AM", "", () => { setWhen(sd, st, eight); startTouched = true; }]);
      [1, 2, 4, 8].forEach((h) => list.push([`${h} h before finish`, "", () => { setWhen(sd, st, new Date(e - h * 36e5)); startTouched = true; }]));
      return list;
    };
    et._chips = () => [["Now", "", () => setWhen(ed, et, roundNow(0))], ["15 min ago", "", () => setWhen(ed, et, roundNow(15))],
      ["30 min ago", "", () => setWhen(ed, et, roundNow(30))], ["1 h ago", "", () => setWhen(ed, et, roundNow(60))]];
    function roundNow(back) { const d = new Date(Date.now() - back * 6e4); d.setSeconds(0, 0); d.setMinutes(d.getMinutes() - (d.getMinutes() % 5)); return d; }
    [sd, st].forEach((i) => i.addEventListener("change", () => { startTouched = true; update(); }));
    [ed, et].forEach((i) => i.addEventListener("change", update));
    if (qty) qty.addEventListener("input", update);
    f.addEventListener("click", (e) => { if (e.target.closest(".numpad")) setTimeout(update, 0); });
    f.addEventListener("change", (e) => {
      if (e.target.name === "machine" && !startTouched) setWhen(sd, st, new Date(`${e.target.dataset.startDate}T${e.target.dataset.startTime}`));
    });
    setTimeout(update, 0);
  }

  // ------------------------------------------------------------ body colour picker (multi)
  // <div class="colorpick" data-name="colors" data-initial='[["Black","#111111"]]'> swatch buttons + .cp-more input[type=color]
  function initColorpick(box) {
    if (box.dataset.ready) return; box.dataset.ready = 1;
    const name = box.dataset.name;
    const chosen = new Map(); // hex -> name
    const out = $(".cp-selected", box);
    try { JSON.parse(box.dataset.initial || "[]").forEach(([n, h]) => chosen.set(h, n)); } catch (e) { /* ignore */ }
    function render() {
      $$(".cp-sw", box).forEach((b) => b.classList.toggle("on", chosen.has(b.dataset.hex)));
      out.innerHTML = chosen.size ? "" : `<span class="dim">No colour selected yet</span>`;
      chosen.forEach((n, h) => {
        const chip = el("span", "cp-chip", `<i style="background:${h}"></i>${esc(n)}<button type="button" aria-label="Remove">×</button>`);
        const hid = el("input"); hid.type = "hidden"; hid.name = name; hid.value = `${n}|${h}`;
        chip.appendChild(hid);
        chip.querySelector("button").addEventListener("click", () => { chosen.delete(h); render(); });
        out.appendChild(chip);
      });
      const cnt = $(".cp-count", box); if (cnt) cnt.textContent = chosen.size ? `${chosen.size} selected` : "";
    }
    $$(".cp-sw", box).forEach((b) => b.addEventListener("click", () => {
      chosen.has(b.dataset.hex) ? chosen.delete(b.dataset.hex) : chosen.set(b.dataset.hex, b.dataset.name); render();
    }));
    const more = $(".cp-more input", box);
    if (more) more.addEventListener("change", () => { chosen.set(more.value.toLowerCase(), "Custom " + more.value.toUpperCase()); render(); });
    render();
  }

  // ------------------------------------------------------------ artwork: camera or gallery
  let dlg = null, stream = null, target = null;
  const UA = navigator.userAgent || "";
  const PHONE_OS = /Android|iPhone|iPad|iPod/i.test(UA) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1) ||
    !!(navigator.userAgentData && navigator.userAgentData.mobile);
  function stopStream() { if (stream) { stream.getTracks().forEach((t) => t.stop()); stream = null; } }
  function mediaDialog() {
    if (dlg) return dlg;
    dlg = el("dialog", "media-dlg", `
      <div class="md-step md-choose">
        <h2>Add artwork photo</h2><div class="urdu">آرٹ ورک کی تصویر کیسے لیں؟</div>
        <div class="md-choices">
          <button type="button" class="md-cam"><img src="/static/erp/icons/color/camera.svg" alt=""><b>Camera</b><small>Take a photo now · کیمرہ</small></button>
          <button type="button" class="md-gal"><img src="/static/erp/icons/color/screens.svg" alt=""><b>Gallery / Files</b><small>Pick a saved image · گیلری</small></button>
        </div>
        <button type="button" class="btn md-x">Cancel</button>
      </div>
      <div class="md-step md-live" hidden>
        <div class="md-top"><select class="kin md-devices"></select><button type="button" class="btn md-x">✕ Close</button></div>
        <div class="md-stage"><video playsinline autoplay muted></video><img class="md-shot" hidden alt=""></div>
        <p class="md-msg"></p>
        <div class="md-actions">
          <button type="button" class="md-shutter" title="Take photo"></button>
          <button type="button" class="btn md-retake" hidden>↺ Retake</button>
          <button type="button" class="btn green md-use" hidden>✓ Use this photo</button>
        </div>
      </div>`);
    document.body.appendChild(dlg);
    const video = $("video", dlg), shot = $(".md-shot", dlg), devs = $(".md-devices", dlg), msg = $(".md-msg", dlg);
    let blob = null;
    const show = (step) => { $$(".md-step", dlg).forEach((s) => (s.hidden = !s.classList.contains(step))); };
    const closeDlg = () => { stopStream(); dlg.close(); };
    $$(".md-x", dlg).forEach((b) => b.addEventListener("click", closeDlg));
    dlg.addEventListener("close", stopStream);
    $(".md-gal", dlg).addEventListener("click", () => { closeDlg(); $(".mp-file", target).click(); });
    // Label the Camera choice for what it will actually do on this device
    $(".md-cam small", dlg).textContent = PHONE_OS ? "Opens the phone camera · کیمرہ" : "Use this computer's webcam · کیمرہ";

    async function start(deviceId) {
      stopStream();
      $(".md-stage", dlg).hidden = false; shot.hidden = true; video.hidden = false; $(".md-shutter", dlg).hidden = false; $(".md-retake", dlg).hidden = $(".md-use", dlg).hidden = true;
      const want = { width: { ideal: 1920 }, height: { ideal: 1080 } };
      stream = await navigator.mediaDevices.getUserMedia({
        video: deviceId ? { ...want, deviceId: { exact: deviceId } } : { ...want, facingMode: { ideal: "environment" } }, audio: false });
      video.srcObject = stream;
      await new Promise((ok) => (video.readyState >= 1 ? ok() : video.addEventListener("loadedmetadata", ok, { once: true })));
    }
    // Why the webcam didn't open, in plain words, with a way forward
    function camError(err) {
      const name = (err && err.name) || "";
      const tips = {
        NotAllowedError: ["Camera is blocked for this site.", "Click the camera / lock icon at the left of the address bar, set Camera to <b>Allow</b>, then press Try again."],
        SecurityError: ["Camera is blocked for this site.", "Click the camera / lock icon at the left of the address bar, set Camera to <b>Allow</b>, then press Try again."],
        NotFoundError: ["No camera found on this computer.", "Plug in a webcam and press Try again, or pick a saved photo."],
        OverconstrainedError: ["This camera can't be used.", "Pick another camera, or press Try again."],
        NotReadableError: ["The camera is busy in another app.", "Close Zoom / Teams / the Camera app (or another browser tab using it), then press Try again."],
        AbortError: ["The camera is busy in another app.", "Close other apps using the camera, then press Try again."],
      }[name] || ["Couldn't start the camera.", "Press Try again, or pick a saved photo."];
      msg.innerHTML = `<b>${tips[0]}</b><br>${tips[1]}<span class="md-errbtns"><button type="button" class="btn primary md-retry">↻ Try again</button><button type="button" class="btn md-gal2">Pick a saved photo</button></span>`;
      $(".md-shutter", dlg).hidden = true; $(".md-stage", dlg).hidden = true; if (!devs.options.length) devs.hidden = true;
      $(".md-retry", dlg).addEventListener("click", openWebcam);
      $(".md-gal2", dlg).addEventListener("click", () => { closeDlg(); $(".mp-file", target).click(); });
    }
    async function openWebcam() {
      show("md-live"); msg.textContent = "Starting camera… allow it if the browser asks · کیمرہ کی اجازت دیں";
      try {
        await start();
        const cams = (await navigator.mediaDevices.enumerateDevices()).filter((d) => d.kind === "videoinput");
        const current = stream.getVideoTracks()[0].getSettings().deviceId;
        devs.innerHTML = cams.map((c, i) => `<option value="${c.deviceId}" ${c.deviceId === current ? "selected" : ""}>📷 ${esc(c.label || "Camera " + (i + 1))}</option>`).join("");
        devs.hidden = cams.length < 2;
        msg.textContent = cams.length > 1 ? `${cams.length} cameras found – pick one above` : "Point at the artwork and press the round button";
      } catch (err) { camError(err); }
    }
    $(".md-cam", dlg).addEventListener("click", () => {
      // Phones & tablets (browser or installed app): open the phone's own camera app – no permission prompts,
      // full-quality photo. Computers: live webcam preview (the camera-app shortcut only opens a file picker there).
      if (PHONE_OS || !(window.isSecureContext && navigator.mediaDevices && navigator.mediaDevices.getUserMedia)) {
        const cam = $(".mp-native-cam", target); cam.value = ""; closeDlg(); cam.click(); return;
      }
      openWebcam();
    });
    devs.addEventListener("change", () => start(devs.value).then(() => (msg.textContent = "Point at the artwork and press the round button")).catch(camError));
    $(".md-shutter", dlg).addEventListener("click", () => {
      if (!video.videoWidth) { msg.textContent = "Camera is still starting – try again in a second"; return; }
      const c = document.createElement("canvas"); c.width = video.videoWidth; c.height = video.videoHeight;
      c.getContext("2d").drawImage(video, 0, 0);
      c.toBlob((b) => { blob = b; shot.src = URL.createObjectURL(b); shot.hidden = false; video.hidden = true;
        $(".md-shutter", dlg).hidden = true; $(".md-retake", dlg).hidden = $(".md-use", dlg).hidden = false; }, "image/jpeg", 0.9);
    });
    $(".md-retake", dlg).addEventListener("click", () => { shot.hidden = true; video.hidden = false; $(".md-shutter", dlg).hidden = false; $(".md-retake", dlg).hidden = $(".md-use", dlg).hidden = true; });
    $(".md-use", dlg).addEventListener("click", () => {
      const file = new File([blob], `artwork-${Date.now()}.jpg`, { type: "image/jpeg" });
      setFile(target, file); closeDlg();
    });
    dlg._show = show;
    return dlg;
  }
  // Phone photos are 3–8 MB; the live server refuses uploads over 4.5 MB. Shrink to ≤1800 px JPEG first.
  function shrink(file) {
    if (!file || !/^image\/(jpeg|png|webp|heic|heif)/i.test(file.type) || file.size < 700 * 1024) return Promise.resolve(file);
    return new Promise((done) => {
      const img = new Image(), url = URL.createObjectURL(file);
      img.onload = () => {
        const k = Math.min(1, 1800 / Math.max(img.naturalWidth, img.naturalHeight));
        const c = document.createElement("canvas");
        c.width = Math.round(img.naturalWidth * k); c.height = Math.round(img.naturalHeight * k);
        const g = c.getContext("2d"); g.fillStyle = "#fff"; g.fillRect(0, 0, c.width, c.height); g.drawImage(img, 0, 0, c.width, c.height);
        URL.revokeObjectURL(url);
        c.toBlob((b) => done(b && b.size < file.size ? new File([b], file.name.replace(/\.\w+$/, "") + ".jpg", { type: "image/jpeg" }) : file), "image/jpeg", 0.82);
      };
      img.onerror = () => { URL.revokeObjectURL(url); done(file); };
      img.src = url;
    });
  }
  function setFile(mp, file) {
    const input = $(".mp-file", mp);
    input._busy = shrink(file).then((small) => {
      const dt = new DataTransfer(); dt.items.add(small);
      input.files = dt.files;
      preview(mp, small);
      input._busy = null;
    });
  }
  // a form waits for photos that are still shrinking
  document.addEventListener("submit", (e) => {
    const busy = $$(".mp-file", e.target).map((i) => i._busy).filter(Boolean);
    if (!busy.length) return;
    e.preventDefault(); e.stopPropagation();
    const f = e.target, btn = e.submitter;
    Promise.all(busy).then(() => (f.requestSubmit ? f.requestSubmit(btn || undefined) : f.submit()));
  }, true);
  function preview(mp, file) {
    const pv = $(".mp-preview", mp);
    if (!file) { pv.hidden = true; $(".mp-open", mp).hidden = false; return; }
    $("img", pv).src = URL.createObjectURL(file);
    $(".mp-name", pv).textContent = file.name;
    pv.hidden = false; $(".mp-open", mp).hidden = true;
  }
  function initMediapick(mp) {
    if (mp.dataset.ready) return; mp.dataset.ready = 1;
    $(".mp-open", mp).addEventListener("click", () => { target = mp; const d = mediaDialog(); d._show("md-choose"); d.showModal(); });
    $(".mp-file", mp).addEventListener("change", (e) => e.target.files[0] ? setFile(mp, e.target.files[0]) : preview(mp, null));
    $(".mp-native-cam", mp).addEventListener("change", (e) => { if (e.target.files[0]) setFile(mp, e.target.files[0]); });
    $(".mp-clear", mp).addEventListener("click", () => { $(".mp-file", mp).value = ""; preview(mp, null); });
  }

  // ------------------------------------------------------------ init all (also used for cloned rows)
  function initAll(root) {
    $$(".numpad", root).forEach(initNumpad);
    $$("select.combo", root).forEach(initCombo);
    $$(".choices[data-quick]", root).forEach(initQuickChoices);
    $$("input[data-datepicker]", root).forEach(initDate);
    $$("input[data-timepicker]", root).forEach(initTime);
    $$(".colorpick", root).forEach(initColorpick);
    $$(".mediapick", root).forEach(initMediapick);
  }
  initAll(document);
  window.MP = { initAll };

  // ------------------------------------------------------------ reports: picking a date reloads the report
  $$("form[data-autosubmit-dates]").forEach((f) => {
    f.addEventListener("change", (e) => { if (e.target.matches("input[data-datepicker]")) f.submit(); });
  });

  // ------------------------------------------------------------ kiosk sleep mode
  const idle = +(document.body.dataset.idle || 0);
  if (idle) {
    let last = Date.now(), lastPing = Date.now();
    const warn = $("#idleWarn"), count = $("#idleCount");
    const wake = () => { last = Date.now(); if (warn) warn.hidden = true; };
    ["pointerdown", "keydown", "touchstart", "wheel", "input"].forEach((ev) => document.addEventListener(ev, wake, { passive: true }));
    setInterval(() => {
      const left = Math.ceil(idle - (Date.now() - last) / 1000);
      if (left <= 0) { location.href = document.body.dataset.sleepUrl; return; }
      if (warn) { warn.hidden = left > 15; if (count) count.textContent = left; }
      // heartbeat so the server doesn't sign out someone busy filling a long form
      if (last > lastPing && Date.now() - lastPing > 30000) { lastPing = Date.now(); fetch("/kiosk/ping/", { credentials: "same-origin" }); }
    }, 1000);
  }

  // ------------------------------------------------------------ PIN dots
  const pin = $(".login-card .pin-input"); // kiosk sign-in only (the team form has its own PIN box)
  if (pin) {
    const dots = $$(".pin-dots i"), LEN = +pin.maxLength || 4;
    const member = pin.form.querySelector("select[name=member]");
    let sent = false;
    const submit = () => {
      if (sent) return;
      if (member && !member.value) { member.form.requestSubmit(); return; } // shows "pick your name"
      sent = true; pin.form.submit();
    };
    pin.addEventListener("input", () => {
      const v = pin.value.replace(/\D/g, "").slice(0, LEN);
      if (v !== pin.value) pin.value = v;
      dots.forEach((d, i) => d.classList.toggle("on", i < v.length));
      if (v.length === LEN && member && member.value) setTimeout(submit, 150); // sign in on the 4th digit
    });
    pin.form.addEventListener("submit", (e) => {
      if (pin.value.length !== LEN) { e.preventDefault(); pin.closest(".field").classList.add("shake"); setTimeout(() => pin.closest(".field").classList.remove("shake"), 500); }
    });
    // A physical keyboard types the PIN from anywhere on the screen (unless a text box is in use).
    document.addEventListener("keydown", (e) => {
      if (e.ctrlKey || e.metaKey || e.altKey || e.target === pin) return;
      if (e.target.closest("input, textarea, select, [contenteditable]")) return;
      const set = (v) => { pin.value = v; pin.dispatchEvent(new Event("input", { bubbles: true })); };
      if (/^\d$/.test(e.key)) { e.preventDefault(); if (pin.value.length < LEN) set(pin.value + e.key); }
      else if (e.key === "Backspace") { e.preventDefault(); set(pin.value.slice(0, -1)); }
      else if (e.key === "Enter" && !e.target.closest("button, a")) { e.preventDefault(); submit(); }
    });
  }

  // ------------------------------------------------------------ admin: show / hide a PIN or password
  document.addEventListener("click", (e) => {
    const b = e.target.closest(".secret .reveal");
    if (!b) return;
    const box = b.closest(".secret"), code = box.querySelector("code");
    if (!box.dataset.mask) box.dataset.mask = code.textContent;
    const show = !box.classList.contains("shown");
    box.classList.toggle("shown", show);
    code.textContent = show ? box.dataset.secret : box.dataset.mask;
    if (show) setTimeout(() => { if (box.classList.contains("shown")) b.click(); }, 15000); // hide again after 15 s
  });

  // ------------------------------------------------------------ sleep screen: any key wakes it
  const sleepLink = $("a.sleep");
  if (sleepLink) document.addEventListener("keydown", () => (location.href = sleepLink.href), { once: true });

  // ------------------------------------------------------------ team form: presets, group toggles, admin
  const teamForm = $("#teamForm");
  if (teamForm) {
    const adminBox = $("#is_admin"), feats = $$("input[name=features]", teamForm);
    const syncAdmin = () => { teamForm.classList.toggle("is-admin", !!(adminBox && adminBox.checked)); };
    $$("[data-preset]", teamForm).forEach((b) => b.addEventListener("click", () => {
      const p = JSON.parse(b.dataset.preset);
      feats.forEach((f) => { if (!f.disabled) f.checked = p.features.includes(f.value); });
      if (adminBox && !adminBox.disabled) adminBox.checked = !!p.admin;
      const rt = $("#role_title"); if (rt && (!rt.value || rt.dataset.auto)) { rt.value = b.dataset.role; rt.dataset.auto = 1; }
      $$("[data-preset]", teamForm).forEach((x) => x.classList.toggle("on", x === b));
      syncAdmin(); counts();
    }));
    $$("[data-group-all]", teamForm).forEach((b) => b.addEventListener("click", () => {
      const boxes = $$(`input[data-group="${b.dataset.groupAll}"]:not(:disabled)`, teamForm);
      const on = !boxes.every((x) => x.checked); boxes.forEach((x) => (x.checked = on)); counts();
    }));
    const counts = () => { const n = feats.filter((f) => f.checked).length; const c = $("#featCount"); if (c) c.textContent = `${n} of ${feats.length} features`; };
    feats.forEach((f) => f.addEventListener("change", counts));
    if (adminBox) adminBox.addEventListener("change", syncAdmin);
    syncAdmin(); counts();
  }

  // ------------------------------------------------------------ RFQ: add/remove design rows
  const rows = $("#rfqRows"), tpl = $("#rowTpl");
  if (rows && tpl) {
    let n = $$(".rfq-row", rows).length;
    const add = () => {
      const html = tpl.innerHTML.replace(/__i__/g, n).replace(/__n__/g, n + 1);
      const wrap = el("div", null, html); const row = wrap.firstElementChild;
      rows.appendChild(row); initAll(row); n++; renumber();
      row.scrollIntoView({ behavior: "smooth", block: "start" });
    };
    const renumber = () => $$(".rfq-row", rows).forEach((r, i) => { const h = $(".rfq-n", r); if (h) h.textContent = i + 1; });
    $("#addRow").addEventListener("click", add);
    rows.addEventListener("click", (e) => { const b = e.target.closest(".rfq-del"); if (b && $$(".rfq-row", rows).length > 1) { b.closest(".rfq-row").remove(); renumber(); } });
    if (!n) add();
  }

  // ------------------------------------------------------------ change a document number (✎ beside quotation, invoice, challan … numbers)
  document.addEventListener("click", (ev) => {
    const pen = ev.target.closest(".docno-pen"); if (!pen) return;
    ev.preventDefault();
    const d = pen.dataset;
    const dlg = el("dialog", "docno-dlg", `
      <form method="post">
        <h2></h2>
        <p class="dim">Type the new number. It must be unique – the app checks before saving.
          The old number stays reserved for this document (old job-card QR codes still open the job).</p>
        <input type="hidden" name="csrfmiddlewaretoken"><input type="hidden" name="next">
        <input class="kin docno-in" name="value" required autocomplete="off" spellcheck="false">
        <p class="docno-err" hidden></p>
        <div class="docno-act"><button type="button" class="btn docno-x">Cancel</button><button class="btn primary">✓ Save number</button></div>
      </form>`);
    const f = $("form", dlg), inp = $(".docno-in", dlg), err = $(".docno-err", dlg);
    f.action = d.docno; $("h2", dlg).textContent = "Change " + d.label.toLowerCase();
    f.csrfmiddlewaretoken.value = d.csrf; f.next.value = d.next;
    inp.value = d.value; inp.maxLength = +d.max || 20;
    const ok = /^[A-Za-z0-9][A-Za-z0-9\/\-_.# ]*$/;
    f.addEventListener("submit", (e) => {
      const v = inp.value.trim();
      let m = "";
      if (!v) m = "The number can't be empty.";
      else if (!ok.test(v)) m = "Use letters, digits, spaces and - / _ . # only, starting with a letter or digit.";
      else if (v === d.value) m = "That's the current number – type a different one, or Cancel.";
      if (m) { e.preventDefault(); err.textContent = m; err.hidden = false; inp.focus(); }
    });
    inp.addEventListener("input", () => { err.hidden = true; });
    $(".docno-x", dlg).addEventListener("click", () => dlg.close());
    dlg.addEventListener("close", () => dlg.remove());
    document.body.appendChild(dlg); dlg.showModal(); inp.select();
  });

  // ------------------------------------------------------------ quotation: live totals
  const priceForm = $("#priceForm");
  if (priceForm) {
    const money = (v) => "Rs " + v.toLocaleString("en-PK", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    const num = (v) => parseFloat(String(v).replace(/[,\s]/g, "")) || 0;
    const NA = '<span class="na">NA</span>';
    const whole = (v) => "Rs " + Math.round(v).toLocaleString("en-PK");
    const range = (lo, hi) => whole(lo) + (Math.round(hi) !== Math.round(lo) ? " – " + Math.round(hi).toLocaleString("en-PK") : "");
    const rates = (v) => (String(v).match(/\d[\d,]*(?:\.\d+)?/g) || []).slice(0, 2).map(num); // "25-30" -> [25, 30]
    const calc = () => {
      // the amount is FINAL rate × FINAL qty; until both are known the line is NA, with an estimate
      // from the expected qty / expected rate when there is one
      let sub = 0, pending = false, lo = 0, hi = 0, estOk = true;
      $$("input.price", priceForm).forEach((i) => {
        const id = i.dataset.item, f = (c) => $(`input.${c}[data-item="${id}"]`, priceForm) || $(`input[name="${c}-${id}"]`, priceForm);
        const fin = f("final"), exp = f("qty"), er = rates((f("erate") || {}).value || "");
        const cell = $(`[data-amount="${id}"]`, priceForm);
        const hasFin = fin && fin.value.trim(), hasRate = i.value.trim() !== "";
        const q = Math.floor(num(hasFin ? fin.value : (exp ? exp.value : 0)));
        if (hasFin && hasRate) {
          const amt = num(i.value) * q; sub += amt; lo += amt; hi += amt;
          if (cell) cell.textContent = money(amt); return;
        }
        pending = true;
        const r = hasRate ? [num(i.value), num(i.value)] : er.length ? [Math.min(...er), Math.max(...er)] : null;
        if (!r) { estOk = false; if (cell) cell.innerHTML = NA; return; }
        lo += r[0] * q; hi += r[1] * q;
        if (cell) cell.innerHTML = NA + `<small class="est">≈ ${range(r[0] * q, r[1] * q)}</small>`;
      });
      const extra = $$("input.extra", priceForm).reduce((s, i) => s + num(i.value), 0);
      $("#subTotal").innerHTML = pending ? NA : money(sub);
      $("#grandTotal").innerHTML = pending ? NA : money(sub + extra);
      const est = $("#estRow"); if (est) { est.hidden = !(pending && estOk); $("#estTotal").textContent = range(lo + extra, hi + extra); }
      const note = $("#qtyNote"); if (note) note.hidden = !pending;
    };
    priceForm.addEventListener("input", calc); calc();
  }

  // ------------------------------------------------------------ accounts: money helpers
  const rs = (v) => "Rs " + (+v || 0).toLocaleString("en-PK", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const ONES = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven", "Twelve", "Thirteen",
    "Fourteen", "Fifteen", "Sixteen", "Seventeen", "Eighteen", "Nineteen"];
  const TENS = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"];
  const w99 = (n) => (n < 20 ? ONES[n] : TENS[Math.floor(n / 10)] + (n % 10 ? " " + ONES[n % 10] : ""));
  const w999 = (n) => [Math.floor(n / 100) ? ONES[Math.floor(n / 100)] + " Hundred" : "", n % 100 ? w99(n % 100) : ""].filter(Boolean).join(" ");
  function words(n) { // Pakistani numbering: crore, lakh, thousand
    if (n < 1000) return w999(n);
    const out = [];
    for (const [size, name] of [[1e7, "Crore"], [1e5, "Lakh"], [1e3, "Thousand"]]) {
      const q = Math.floor(n / size); n %= size; if (q) out.push(words(q) + " " + name);
    }
    if (n) out.push(w999(n));
    return out.join(" ");
  }
  function sayAmount(input, box) {
    if (!input || !box) return;
    const f = () => { const v = Math.floor(parseFloat((input.value || "").replace(/,/g, "")) || 0); box.textContent = v ? "Rupees " + words(v) + " only" : ""; };
    input.addEventListener("input", f); f();
  }
  sayAmount($("#amt"), $("#amtWords"));

  // ------------------------------------------------------------ invoice form: live totals + extra charges
  const invForm = $("#invForm") || $("#billForm"); // vendor bills share the same live totals
  if (invForm) {
    const num = (i) => parseFloat(((i && i.value) || "").replace(/,/g, "")) || 0;
    const calc = () => {
      let sub = 0;
      $$("[data-line]", invForm).forEach((r) => {
        const pick = $(".pick", r) || (r.dataset.grn && document.getElementById("grn-" + r.dataset.grn)), on = !pick || pick.checked;
        const amt = on ? num($(".lq", r)) * num($(".lr", r)) : 0;
        r.classList.toggle("off", !on); $(".la", r).textContent = on ? rs(amt) : "–"; sub += amt;
      });
      const disc = num($("#disc")), taxable = Math.max(sub - disc, 0), tax = Math.round(taxable * num($("#taxr"))) / 100;
      $("#tSub").textContent = rs(sub); $("#tTax").textContent = rs(tax); $("#tTotal").textContent = rs(taxable + tax);
    };
    const rowsBox = $("#extraRows"), xtpl = $("#extraTpl");
    let xi = $$(".xrow", rowsBox).length;
    $$("[data-extra]", invForm).forEach((b) => b.addEventListener("click", () => {
      const row = el("div", null, xtpl.innerHTML.replace(/__i__/g, xi++)).firstElementChild;
      rowsBox.appendChild(row); $("input[name$=-desc]", row).value = b.dataset.extra;
      (b.dataset.extra ? $(".lr", row) : $("input[name$=-desc]", row)).focus(); calc();
    }));
    rowsBox.addEventListener("click", (e) => { const d = e.target.closest(".xdel"); if (d) { d.closest(".xrow").remove(); calc(); } });
    // ticking a job focuses its rate if empty
    invForm.addEventListener("change", (e) => {
      if (e.target.matches(".pick") && e.target.checked) { const r = $(".lr", e.target.closest("tr")); if (r && !r.value) r.focus(); }
      if (e.target.matches(".pickgrn") && e.target.checked) { const r = $$(`[data-grn="${e.target.value}"] .lr`, invForm).find((x) => !x.value); if (r) r.focus(); }
      calc();
    });
    invForm.addEventListener("input", calc); calc();
  }

  // ------------------------------------------------------------ receive payment: shortcuts
  $$("[data-payform]").forEach((f) => {
    const amount = $("#amount", f);
    sayAmount(amount, $("#amountWords", f));
    const fillBtn = $("[data-fill]", f);
    const syncFill = () => {
      const r = $("input[name=invoice]:checked, input[name=bill]:checked", f);
      if (!fillBtn || fillBtn.dataset.fill !== "balance" && !r) return;
      if (r) {
        const bal = r.dataset.balance;
        fillBtn.hidden = !bal; if (bal) { fillBtn.dataset.value = bal; fillBtn.textContent = "Full balance · " + rs(bal); }
      }
    };
    if (fillBtn) fillBtn.addEventListener("click", () => {
      const v = fillBtn.dataset.fill === "balance" ? fillBtn.dataset.value : fillBtn.dataset.fill;
      amount.value = (+v).toFixed(2).replace(/\.00$/, ""); amount.dispatchEvent(new Event("input", { bubbles: true }));
    });
    // cash → cash box, bank/cheque/online → first bank (unless already a bank)
    const pickAccount = () => {
      const m = ($("input[name=method]:checked", f) || {}).value; if (!m) return;
      const cur = $("input[name=account]:checked", f);
      const want = m === "cash" ? "cash" : "bank";
      if (cur && (cur.dataset.kind === want || (want === "bank" && cur.dataset.kind !== "cash"))) return;
      const t = $(`input[name=account][data-kind=${want}]`, f) || $("input[name=account]", f); if (t) t.checked = true;
    };
    // paying out: warn when the chosen account doesn't hold enough
    const warn = $("#accWarn", f);
    const checkFunds = () => {
      if (!warn) return;
      const a = $("input[name=account]:checked", f), amt = parseFloat(amount.value || "0");
      const avail = a && a.dataset.available !== undefined ? parseFloat(a.dataset.available) : null;
      warn.hidden = !(avail !== null && amt > 0 && amt > avail);
      if (!warn.hidden) warn.innerHTML = `⚠ ${a.dataset.name} only has <b>${rs(avail)}</b>. Saving will take it below zero. <span class="urdu">اکاؤنٹ میں اتنی رقم نہیں</span>`;
    };
    amount.addEventListener("input", checkFunds);
    f.addEventListener("change", (e) => {
      if (e.target.name === "invoice" || e.target.name === "bill") syncFill();
      if (e.target.name === "method") pickAccount();
      checkFunds();
    });
    syncFill(); pickAccount(); checkFunds();
  });

  // ------------------------------------------------------------ account form: bank fields only for bank / wallet
  const accForm = $("#accForm");
  if (accForm) {
    const sync = () => { const k = ($("input[name=kind]:checked", accForm) || {}).value; accForm.classList.toggle("is-cash", k === "cash"); };
    accForm.addEventListener("change", sync); sync();
  }

  // ------------------------------------------------------------ misc
  const back = $("[data-autoreturn]");
  if (back) setTimeout(() => (location.href = back.getAttribute("href")), 6000);
  if (document.body.dataset.autoprint) window.addEventListener("load", () => setTimeout(() => window.print(), 400));
})();

// ------------------------------------------------------------ install as app + full screen
(function () {
  const root = document.documentElement;
  const installed = () => matchMedia("(display-mode: standalone)").matches || navigator.standalone === true ||
    (matchMedia("(display-mode: fullscreen)").matches && !document.fullscreenElement);
  const fsOn = () => !!(document.fullscreenElement || document.webkitFullscreenElement);
  const canFs = !!(root.requestFullscreen || root.webkitRequestFullscreen);
  const enterFs = () => (root.requestFullscreen ? root.requestFullscreen({ navigationUI: "hide" }) : Promise.resolve(root.webkitRequestFullscreen()));
  const exitFs = () => (document.exitFullscreen ? document.exitFullscreen() : document.webkitExitFullscreen());
  let installEvt = null;
  let leaving = false;

  function sync() {
    root.classList.toggle("is-fs", fsOn());
    document.querySelectorAll("[data-fullscreen]").forEach((b) => (b.hidden = !canFs || (installed() && !fsOn())));
    document.querySelectorAll("[data-install]").forEach((b) => (b.hidden = !installEvt || installed()));
  }

  if ("serviceWorker" in navigator && window.isSecureContext) navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(() => {});

  window.addEventListener("beforeinstallprompt", (e) => { e.preventDefault(); installEvt = e; sync(); });
  window.addEventListener("appinstalled", () => { installEvt = null; sync(); });
  document.addEventListener("click", (e) => {
    const ib = e.target.closest("[data-install]");
    if (ib && installEvt) { installEvt.prompt(); installEvt.userChoice.finally(() => { installEvt = null; sync(); }); }
    const fb = e.target.closest("[data-fullscreen]");
    if (fb) {
      if (fsOn()) { localStorage.setItem("mp-fs", "0"); exitFs(); }
      else { localStorage.setItem("mp-fs", "1"); enterFs().catch(() => {}); }
    }
  });

  // A browser tab drops full screen on every page change. If staff switched it on,
  // the first touch on the next page turns it back on (browsers need a touch to allow it).
  window.addEventListener("beforeunload", () => (leaving = true));
  document.addEventListener("fullscreenchange", () => {
    if (!fsOn() && !leaving) localStorage.setItem("mp-fs", "0"); // pressed Esc / Exit
    sync();
  });
  if (canFs && !installed() && localStorage.getItem("mp-fs") === "1") {
    const evs = ["pointerdown", "pointerup", "keydown"];
    const again = (e) => {
      if (e.target.closest && e.target.closest("[data-fullscreen]")) return; // the button handles itself
      if (fsOn()) return evs.forEach((ev) => document.removeEventListener(ev, again, true));
      enterFs().then(() => evs.forEach((ev) => document.removeEventListener(ev, again, true))).catch(() => {});
    };
    evs.forEach((ev) => document.addEventListener(ev, again, true));
  }
  sync();
})();


// ------------------------------------------------------------ on-screen keyboard (touch screens without one)
// Toggle with any [data-osk] button. When on, tapping a text box slides up a big keyboard and the
// device's own keyboard is held back (inputmode="none") so only one shows. Number boxes keep their numpad.
(function () {
  const KEY = "mp-osk";
  let on = localStorage.getItem(KEY) === "1";
  let target = null, shift = false, sym = false, repeat = null;
  const TEXTY = /^(text|search|password|email|tel|url|number)$/;
  const LAYOUT = {
    abc: [
      ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "{bksp}"],
      ["q", "w", "e", "r", "t", "y", "u", "i", "o", "p"],
      ["a", "s", "d", "f", "g", "h", "j", "k", "l", "{enter}"],
      ["{shift}", "z", "x", "c", "v", "b", "n", "m", ",", ".", "-"],
      ["{sym}", "@", "{space}", "/", "{hide}"],
    ],
    sym: [
      ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "{bksp}"],
      ["!", "#", "&", "(", ")", "+", "=", "*", "%", "_"],
      [":", ";", "'", "\"", "?", "<", ">", "[", "]", "{enter}"],
      ["{abc}", "×", "÷", "~", "$", "|", "\\", "^", "{", "}", "'"],
      ["{abc}", "@", "{space}", "/", "{hide}"],
    ],
  };
  const ui = (name) => `<span class="ui" style="--i:url(/static/erp/icons/ui/${name}.svg)" aria-hidden="true"></span>`;
  const LABEL = {
    "{bksp}": ui("backspace"), "{enter}": "Done", "{shift}": ui("arrow-big-up"), "{sym}": "?123", "{abc}": "ABC",
    "{space}": "space", "{hide}": ui("keyboard-hide"),
  };
  const WIDE = { "{bksp}": "w15", "{enter}": "w15 go", "{shift}": "w15", "{sym}": "w15", "{abc}": "w15", "{space}": "space", "{hide}": "w15" };

  const eligible = (n) => {
    if (!n || !n.matches || n.disabled || n.readOnly) return false;
    if (n.matches("textarea")) return true;
    if (!n.matches("input") || !TEXTY.test((n.getAttribute("type") || "text").toLowerCase())) return false;
    if (n.hasAttribute("data-padded")) return false; // has the page's own number pad
    return !(n.id && document.querySelector(`.numpad[data-for="${CSS.escape(n.id)}"]`));
  };

  const pad = document.createElement("div");
  pad.className = "osk"; pad.setAttribute("aria-hidden", "true");
  document.body.appendChild(pad);

  function labelFor(t) {
    const f = t.closest(".field, label");
    const l = (t.id && document.querySelector(`label[for="${CSS.escape(t.id)}"]`)) || (f && f.querySelector("label, .flabel"));
    const txt = l ? (l.childNodes[0] && l.childNodes[0].textContent || l.textContent) : (t.placeholder || "");
    return txt.replace(/^\d+\s*·\s*/, "").trim();
  }
  function draw() {
    const rows = LAYOUT[sym ? "sym" : "abc"];
    pad.innerHTML = `<div class="osk-inner"><div class="osk-bar">${ui("keyboard")}<span>Typing in <b>${target ? labelFor(target) || "text box" : ""}</b></span></div>` +
      rows.map((r) => `<div class="osk-row">${r.map((k) => {
        const special = k.length > 1 && k[0] === "{";
        const cap = special ? LABEL[k] : (shift ? k.toUpperCase() : k);
        const enter = k === "{enter}" && target && target.matches("textarea") ? ui("corner-down-left") : cap;
        return `<button type="button" tabindex="-1" class="osk-key ${special ? "mod " + (WIDE[k] || "") : ""} ${k === "{shift}" && shift ? "on" : ""}" data-k="${k.replace(/"/g, "&quot;")}">${k === "{enter}" ? enter : cap}</button>`;
      }).join("")}</div>`).join("") + "</div>";
  }
  function show(t) {
    target = t; draw();
    pad.classList.add("show");
    document.body.classList.add("osk-open");
    document.body.style.setProperty("--osk-h", pad.offsetHeight + 12 + "px");
    setTimeout(() => t.scrollIntoView({ block: "center", behavior: "smooth" }), 60);
  }
  function hide() {
    pad.classList.remove("show"); document.body.classList.remove("osk-open"); target = null;
  }
  function holdOsKeyboard(t, hold) {
    if (hold) { if (!t.hasAttribute("data-osk-im")) t.setAttribute("data-osk-im", t.getAttribute("inputmode") || ""); t.setAttribute("inputmode", "none"); }
    else if (t.hasAttribute("data-osk-im")) { const im = t.getAttribute("data-osk-im"); im ? t.setAttribute("inputmode", im) : t.removeAttribute("inputmode"); t.removeAttribute("data-osk-im"); }
  }

  function insert(text) {
    const t = target; if (!t) return;
    let s = null, e = null;
    try { s = t.selectionStart; e = t.selectionEnd; } catch (_) { /* email/number have no caret API */ }
    if (t.maxLength > 0 && t.value.length - ((e ?? 0) - (s ?? 0)) + text.length > t.maxLength) return;
    if (s === null) t.value += text; else t.setRangeText(text, s, e, "end");
    t.dispatchEvent(new Event("input", { bubbles: true }));
  }
  function backspace() {
    const t = target; if (!t) return;
    let s = null, e = null;
    try { s = t.selectionStart; e = t.selectionEnd; } catch (_) {}
    if (s === null) t.value = t.value.slice(0, -1);
    else if (s !== e) t.setRangeText("", s, e, "end");
    else if (s > 0) t.setRangeText("", s - 1, s, "end");
    t.dispatchEvent(new Event("input", { bubbles: true }));
  }
  function press(k) {
    if (!target) return;
    if (k === "{bksp}") return backspace();
    if (k === "{shift}") { shift = !shift; return draw(); }
    if (k === "{sym}" || k === "{abc}") { sym = k === "{sym}"; shift = false; return draw(); }
    if (k === "{hide}") { const t = target; hide(); t.blur(); return; }
    if (k === "{space}") return insert(" ");
    if (k === "{enter}") {
      if (target.matches("textarea")) return insert("\n");
      const t = target;
      const ev = new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true });
      if (t.dispatchEvent(ev)) { hide(); t.blur(); } // a dropdown search picks its highlighted name itself
      return;
    }
    insert(shift ? k.toUpperCase() : k);
    if (shift) { shift = false; draw(); }
  }

  pad.addEventListener("pointerdown", (e) => {
    const b = e.target.closest(".osk-key");
    e.preventDefault(); // keep the text box focused
    if (!b) return;
    b.classList.add("down");
    press(b.dataset.k);
    if (b.dataset.k === "{bksp}") repeat = setTimeout(function again() { backspace(); repeat = setTimeout(again, 70); }, 450);
  });
  const release = () => { clearTimeout(repeat); repeat = null; $$k(".osk-key.down").forEach((b) => b.classList.remove("down")); };
  const $$k = (s) => Array.from(pad.querySelectorAll(s));
  ["pointerup", "pointercancel", "pointerleave"].forEach((ev) => pad.addEventListener(ev, release));
  pad.addEventListener("mousedown", (e) => e.preventDefault());
  pad.addEventListener("click", (e) => e.stopPropagation()); // don't close dropdowns / calendars behind it

  document.addEventListener("focusin", (e) => {
    if (!on || !eligible(e.target)) return;
    holdOsKeyboard(e.target, true);
    show(e.target);
  });
  document.addEventListener("focusout", (e) => {
    if (eligible(e.target)) holdOsKeyboard(e.target, false);
    setTimeout(() => { if (target && !eligible(document.activeElement)) hide(); }, 120);
  });
  // A tablet's own keyboard was held back on focus; a second tap re-shows ours if it was hidden.
  document.addEventListener("pointerdown", (e) => {
    if (on && eligible(e.target) && e.target === document.activeElement && !pad.classList.contains("show")) { holdOsKeyboard(e.target, true); show(e.target); }
  });

  function syncBtns() {
    document.querySelectorAll("[data-osk]").forEach((b) => {
      b.classList.toggle("on", on); b.setAttribute("aria-pressed", on);
      const l = b.querySelector(".osk-state"); if (l) l.textContent = on ? "On" : "Off";
    });
  }
  document.addEventListener("click", (e) => {
    if (!e.target.closest("[data-osk]")) return;
    on = !on; localStorage.setItem(KEY, on ? "1" : "0"); syncBtns();
    const a = document.activeElement;
    if (on) {
      const t = eligible(a) ? a : Array.from(document.querySelectorAll("input, textarea")).find((n) => eligible(n) && n.offsetParent && !n.value);
      if (t) { holdOsKeyboard(t, true); if (t === a) show(t); else t.focus(); }
    } else { if (target) holdOsKeyboard(target, false); hide(); }
  });
  syncBtns();
})();
