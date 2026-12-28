// Mehran Prints – public website: menu, animations, technique explorer, FAQ, enquiry form, hero video.
(function () {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const REDUCE = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ---------------------------------------------------------------- toast
  const toastEl = $(".toast"); let toastT;
  const toast = (msg) => { toastEl.textContent = msg; toastEl.hidden = false; clearTimeout(toastT); toastT = setTimeout(() => (toastEl.hidden = true), 2600); };

  // ---------------------------------------------------------------- header, progress bar, back-to-top, active menu link
  const nav = $(".nav"), bar = $(".progress span"), toTop = $(".to-top"), hero = $(".hero");
  const sections = $$("main section[id]"), links = $$(".menu a[href^='#']");
  const onScroll = () => {
    const y = window.scrollY, h = document.documentElement.scrollHeight - innerHeight;
    // transparent while over the hero, white once the hero has scrolled up under the header
    nav.classList.toggle("solid", !hero || y > hero.offsetHeight - nav.offsetHeight - 10);
    bar.style.setProperty("--p", h > 0 ? (y / h).toFixed(4) : 0);
    toTop.hidden = y < innerHeight * 0.9;
    let current = "";
    sections.forEach((s) => { if (s.getBoundingClientRect().top < innerHeight * 0.35) current = s.id; });
    links.forEach((a) => a.classList.toggle("active", a.getAttribute("href") === "#" + current));
    timeline();
  };
  toTop.addEventListener("click", () => window.scrollTo({ top: 0, behavior: REDUCE ? "auto" : "smooth" }));

  // phone menu
  const toggle = $(".nav-toggle"), menu = $("#menu");
  toggle.addEventListener("click", () => {
    const open = toggle.getAttribute("aria-expanded") !== "true";
    toggle.setAttribute("aria-expanded", open); menu.classList.toggle("open", open); nav.classList.toggle("open-menu", open);
  });
  menu.addEventListener("click", (e) => { if (e.target.closest("a")) { toggle.setAttribute("aria-expanded", "false"); menu.classList.remove("open"); nav.classList.remove("open-menu"); } });

  // ---------------------------------------------------------------- reveal on scroll
  const reveals = $$(".reveal");
  if ("IntersectionObserver" in window && !REDUCE) {
    const io = new IntersectionObserver((entries) => entries.forEach((e) => {
      if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); }
    }), { threshold: 0.12, rootMargin: "0px 0px -40px 0px" });
    reveals.forEach((r) => io.observe(r));
  } else reveals.forEach((r) => r.classList.add("in"));

  // ---------------------------------------------------------------- process line fills as you scroll
  const tl = $(".timeline"), tlLine = $(".tl-line");
  function timeline() {
    if (!tl || !tlLine || REDUCE) return;
    const r = tl.getBoundingClientRect(), p = (innerHeight * 0.75 - r.top) / (r.height * 0.9);
    tlLine.style.setProperty("--tl", Math.max(0, Math.min(1, p)).toFixed(3));
  }
  window.addEventListener("scroll", onScroll, { passive: true }); window.addEventListener("resize", onScroll); onScroll();

  // ---------------------------------------------------------------- hero: rotating words
  const words = $$(".rot-words b"), rw = $(".rot-words");
  // the box takes the width of the word showing, so the line stays centred
  const fit = (w) => { if (rw && w) rw.style.width = w.offsetWidth + "px"; };
  fit($(".rot-words b.on")); if (document.fonts) document.fonts.ready.then(() => fit($(".rot-words b.on")));
  window.addEventListener("resize", () => fit($(".rot-words b.on")));
  if (words.length > 1 && !REDUCE) {
    let i = 0;
    setInterval(() => {
      if (document.hidden) return;
      const cur = words[i]; i = (i + 1) % words.length; const next = words[i];
      cur.classList.remove("on"); cur.classList.add("out");
      next.classList.remove("out"); next.classList.add("on"); fit(next);
      setTimeout(() => cur.classList.remove("out"), 600);
    }, 2400);
  }

  // ---------------------------------------------------------------- technique explorer (tabs, arrow keys)
  const tabs = $$(".tab");
  const showTab = (t, focus) => {
    tabs.forEach((x) => { const on = x === t; x.classList.toggle("on", on); x.setAttribute("aria-selected", on); x.tabIndex = on ? 0 : -1;
      const p = document.getElementById(x.getAttribute("aria-controls")); p.hidden = !on; p.classList.toggle("on", on); });
    if (focus) t.focus();
  };
  tabs.forEach((t, i) => {
    t.addEventListener("click", () => showTab(t));
    t.addEventListener("keydown", (e) => {
      const k = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[e.key];
      if (k) { e.preventDefault(); showTab(tabs[(i + k + tabs.length) % tabs.length], true); }
      if (e.key === "Home") { e.preventDefault(); showTab(tabs[0], true); }
      if (e.key === "End") { e.preventDefault(); showTab(tabs[tabs.length - 1], true); }
    });
  });

  // ---------------------------------------------------------------- FAQ: smooth open / close, one at a time
  $$(".faq details").forEach((d) => {
    $("summary", d).addEventListener("click", (e) => {
      if (REDUCE) return;
      e.preventDefault();
      if (d.open) { d.classList.add("closing"); setTimeout(() => { d.open = false; d.classList.remove("closing"); }, 330); }
      else {
        $$(".faq details[open]").forEach((o) => { if (o !== d) { o.classList.add("closing"); setTimeout(() => { o.open = false; o.classList.remove("closing"); }, 330); } });
        d.classList.add("opening"); d.open = true; requestAnimationFrame(() => requestAnimationFrame(() => d.classList.remove("opening")));
      }
    });
  });

  // ---------------------------------------------------------------- copy email
  $$(".copy").forEach((b) => b.addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(b.dataset.copy); } catch (_) {
      const t = document.createElement("textarea"); t.value = b.dataset.copy; document.body.appendChild(t); t.select(); document.execCommand("copy"); t.remove();
    }
    b.textContent = "Copied ✓"; b.classList.add("done"); toast("Email address copied");
    setTimeout(() => { b.textContent = "Copy"; b.classList.remove("done"); }, 2000);
  }));

  // ---------------------------------------------------------------- enquiry form
  const form = $(".enq-form"), done = $(".enq-done");
  if (form) {
    const pick = (name, label) => {
      const r = $$(`input[name="${name}"]`, form).find((x) => (x.dataset.name || "").toLowerCase().replace(/[^a-z]/g, "").startsWith(label.toLowerCase().replace(/[^a-z]/g, "").replace(/s$/, "")));
      if (r) { r.checked = true; r.dispatchEvent(new Event("change", { bubbles: true })); }
    };
    // "Ask for sublimation", "Hoodies" … fill the form in
    $$(".pick-tech").forEach((a) => a.addEventListener("click", () => { pick("technique", a.dataset.tech); toast(a.dataset.tech + " selected"); }));
    $$(".pick-prod").forEach((a) => a.addEventListener("click", () => { pick("product", a.dataset.prod); toast(a.dataset.prod + " selected"); }));

    // quantity quick picks
    const qty = form.qty, nameIn = form.elements.namedItem("name");
    $$(".qty-quick button", form).forEach((b) => b.addEventListener("click", () => { qty.value = b.dataset.q; clearErr("qty"); qty.focus(); }));
    qty.addEventListener("blur", () => { const n = parseInt(qty.value.replace(/[^\d]/g, ""), 10); if (n) qty.value = n.toLocaleString("en-US"); });

    // character counter
    const msg = form.message, count = $(".count", form);
    const upd = () => { count.textContent = msg.value.length ? `${msg.value.length} / ${count.dataset.max}` : ""; };
    msg.addEventListener("input", upd); upd();

    // artwork: drag & drop, preview, shrink big photos so they fit the upload limit
    const drop = $(".drop", form), file = form.artwork, prev = $(".drop-prev", form);
    let art = null;
    const showArt = (f) => {
      if (!f) return;
      if (!/^image\//.test(f.type)) { setErr("artwork", "Please attach a picture (JPG or PNG) of the design."); return; }
      clearErr("artwork");
      shrink(f).then((small) => {
        art = small; prev.src = URL.createObjectURL(small);
        $(".drop-name", form).textContent = f.name;
        $(".drop-empty", form).hidden = true; $(".drop-full", form).hidden = false;
      });
    };
    drop.addEventListener("click", (e) => { if (!e.target.closest(".drop-x")) file.click(); });
    drop.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); file.click(); } });
    file.addEventListener("change", () => showArt(file.files[0]));
    ["dragenter", "dragover"].forEach((t) => drop.addEventListener(t, (e) => { e.preventDefault(); drop.classList.add("over"); }));
    ["dragleave", "drop"].forEach((t) => drop.addEventListener(t, (e) => { e.preventDefault(); drop.classList.remove("over"); }));
    drop.addEventListener("drop", (e) => showArt(e.dataTransfer.files[0]));
    $(".drop-x", form).addEventListener("click", () => {
      art = null; file.value = ""; $(".drop-empty", form).hidden = false; $(".drop-full", form).hidden = true;
    });
    function shrink(f) {
      if (f.size < 1.5e6 || !window.createImageBitmap) return Promise.resolve(f);
      return createImageBitmap(f).then((bmp) => {
        const s = Math.min(1, 2200 / Math.max(bmp.width, bmp.height)), c = document.createElement("canvas");
        c.width = Math.round(bmp.width * s); c.height = Math.round(bmp.height * s);
        c.getContext("2d").drawImage(bmp, 0, 0, c.width, c.height);
        return new Promise((res) => c.toBlob((b) => res(b ? new File([b], f.name.replace(/\.\w+$/, "") + ".jpg", { type: "image/jpeg" }) : f), "image/jpeg", 0.85));
      }).catch(() => f);
    }

    // errors
    const errBox = $(".form-err", form);
    function setErr(name, text) {
      const el = $(`.f-err[data-for="${name}"]`, form); if (el) el.textContent = text;
      const wrap = (form.elements[name] && (form.elements[name].closest ? form.elements[name].closest(".f, .f-chips") : null)) || (el && el.closest(".f, .f-chips"));
      if (wrap) { wrap.classList.remove("bad"); void wrap.offsetWidth; wrap.classList.add("bad"); }
    }
    function clearErr(name) {
      const el = $(`.f-err[data-for="${name}"]`, form); if (el) el.textContent = "";
      const w = el && el.closest(".f, .f-chips"); if (w) w.classList.remove("bad");
    }
    form.addEventListener("input", (e) => { if (e.target.name) clearErr(e.target.name); });
    form.addEventListener("change", (e) => { if (e.target.name) clearErr(e.target.name); });

    function check() {
      const bad = {};
      if (!$("input[name=product]:checked", form)) bad.product = "Pick what we'll be printing on.";
      if (!(parseInt(qty.value.replace(/[^\d]/g, ""), 10) > 0)) bad.qty = "Roughly how many pieces? An estimate is fine.";
      if (nameIn.value.trim().length < 2) bad.name = "Please tell us your name.";
      const digits = form.phone.value.replace(/\D/g, "");
      if (digits.length < 10 || digits.length > 15) bad.phone = "Enter a WhatsApp / phone number we can reach you on, e.g. 0300 1234567.";
      if (form.email.value && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email.value)) bad.email = "That email address doesn't look right.";
      return bad;
    }

    const send = $(".send", form);
    form.addEventListener("submit", async (e) => {
      e.preventDefault(); errBox.hidden = true;
      const bad = check();
      if (Object.keys(bad).length) {
        Object.entries(bad).forEach(([k, v]) => setErr(k, v));
        const first = $(".f.bad input, .f-chips.bad input", form); if (first) first.focus({ preventScroll: true });
        (first || form).closest(".f, .f-chips, form").scrollIntoView({ behavior: REDUCE ? "auto" : "smooth", block: "center" });
        return;
      }
      const fd = new FormData(form); fd.delete("artwork"); if (art) fd.append("artwork", art, art.name);
      send.classList.add("busy"); $(".send-t", send).textContent = "Sending…";
      try {
        const r = await fetch(form.action, { method: "POST", body: fd, headers: { "X-Requested-With": "fetch" }, credentials: "same-origin" });
        const data = await r.json().catch(() => ({ ok: false, errors: { form: "Something went wrong – please try again, or WhatsApp us." } }));
        if (data.ok) {
          $(".enq-ref", done).textContent = data.ref;
          $(".enq-art-fail", done).hidden = data.artwork_saved !== false;
          form.hidden = true; done.hidden = false;
          // replay the tick animation
          const t = $(".tick-draw", done); t.replaceWith(t.cloneNode(true));
          done.focus(); done.scrollIntoView({ behavior: REDUCE ? "auto" : "smooth", block: "center" });
        } else {
          const errs = data.errors || {};
          Object.entries(errs).forEach(([k, v]) => { if (k === "form") { errBox.textContent = v; errBox.hidden = false; } else setErr(k, v); });
          if (errs.form) errBox.scrollIntoView({ behavior: REDUCE ? "auto" : "smooth", block: "center" });
        }
      } catch (_) {
        errBox.textContent = "No connection – please check your internet and try again, or WhatsApp us."; errBox.hidden = false;
      } finally { send.classList.remove("busy"); $(".send-t", send).textContent = "Send enquiry"; }
    });

    $(".enq-again", done).addEventListener("click", () => {
      form.reset(); art = null; $(".drop-empty", form).hidden = false; $(".drop-full", form).hidden = true; upd();
      done.hidden = true; form.hidden = false; nameIn.focus();
      if (location.search) history.replaceState(null, "", location.pathname + "#enquiry");
    });
  }

  // ---------------------------------------------------------------- hero video: autoplays muted; pause button; data saver
  const video = hero && $(".hero-video", hero);
  if (!video) return;
  const btn = $(".hero-pause", hero), source = $("source", video);
  const noVideo = () => { hero.classList.add("no-video"); btn.hidden = true; };
  if (navigator.connection && navigator.connection.saveData) { source.removeAttribute("src"); video.load(); noVideo(); return; }
  source.addEventListener("error", noVideo);          // no hero.mp4 yet → animated brand gradient instead
  video.addEventListener("error", noVideo);
  let userPaused = REDUCE;
  const setBtn = () => { btn.classList.toggle("paused", video.paused); btn.setAttribute("aria-label", video.paused ? "Play background video" : "Pause background video"); };
  video.addEventListener("playing", () => { btn.hidden = false; setBtn(); });
  video.addEventListener("pause", setBtn);
  if (REDUCE) { video.removeAttribute("autoplay"); video.pause(); video.addEventListener("loadeddata", () => { btn.hidden = false; setBtn(); }, { once: true }); }
  else { const p = video.play(); if (p && p.catch) p.catch(() => { btn.hidden = false; setBtn(); }); }
  btn.addEventListener("click", () => { if (video.paused) { userPaused = false; video.play(); } else { userPaused = true; video.pause(); } setBtn(); });
  if ("IntersectionObserver" in window) {
    new IntersectionObserver(([e]) => {
      if (userPaused || hero.classList.contains("no-video")) return;
      if (e.isIntersecting) video.play().catch(() => {}); else video.pause();
    }, { threshold: 0.1 }).observe(hero);
  }
})();
