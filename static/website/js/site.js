// Mehran Prints – public website: menu, animations, method pictures, method finder, step player, FAQ, enquiry form, hero video.
(function () {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const REDUCE = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ---------------------------------------------------------------- toast
  const toastEl = $(".toast"); let toastT;
  const toast = (msg) => { toastEl.textContent = msg; toastEl.hidden = false; clearTimeout(toastT); toastT = setTimeout(() => (toastEl.hidden = true), 2600); };

  // ---------------------------------------------------------------- header, progress bar, back-to-top, active menu link
  const nav = $(".nav"), bar = $(".progress span"), toTop = $(".to-top"), hero = $(".hero");
  const sections = $$("main section[id]"), links = $$(".menu > a[href^='#'], .subnav a[href^='#']");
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
  const closeMenu = () => { toggle.setAttribute("aria-expanded", "false"); menu.classList.remove("open"); nav.classList.remove("open-menu"); setSub(false); };
  toggle.addEventListener("click", () => {
    const open = toggle.getAttribute("aria-expanded") !== "true";
    if (!open) return closeMenu();
    toggle.setAttribute("aria-expanded", "true"); menu.classList.add("open"); nav.classList.add("open-menu");
  });
  menu.addEventListener("click", (e) => { if (e.target.closest("a")) closeMenu(); });

  // Services dropdown: hover on desktop, tap / Enter anywhere; Escape and outside clicks close it
  const sub = $(".has-sub"), subBtn = $(".sub-btn");
  function setSub(open) { if (!sub) return; sub.classList.toggle("open", open); subBtn.setAttribute("aria-expanded", open); }
  if (sub) {
    subBtn.addEventListener("click", () => setSub(!sub.classList.contains("open")));
    document.addEventListener("click", (e) => { if (!sub.contains(e.target)) setSub(false); });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && sub.classList.contains("open")) { setSub(false); subBtn.focus(); } });
    sub.addEventListener("focusout", (e) => { if (!sub.contains(e.relatedTarget) && innerWidth > 900) setSub(false); });
  }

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

  // ---------------------------------------------------------------- method pictures play only while on screen
  const pics = $$(".vis");
  if ("IntersectionObserver" in window && !REDUCE) {
    const po = new IntersectionObserver((entries) => entries.forEach((e) => e.target.classList.toggle("play", e.isIntersecting)), { threshold: 0.35 });
    pics.forEach((v) => po.observe(v));
  }

  // ---------------------------------------------------------------- compare table: highlight the column under the pointer
  $$(".compare").forEach((t) => {
    t.addEventListener("mouseover", (e) => {
      const c = e.target.closest("[data-col]"); const col = c && c.dataset.col;
      $$("[data-col]", t).forEach((x) => x.classList.toggle("hov", !!col && x.dataset.col === col));
    });
    t.addEventListener("mouseleave", () => $$(".hov", t).forEach((x) => x.classList.remove("hov")));
  });

  // ---------------------------------------------------------------- step player ("How it works" on a method's page)
  const stepper = $(".stepper");
  if (stepper) {
    const items = $$(".st", stepper), show = $(".st-show", stepper), playBtn = $(".st-play", stepper);
    let cur = 0, timer = null, playing = !REDUCE, seen = false;
    const go = (i) => {
      cur = (i + items.length) % items.length;
      items.forEach((li, k) => { li.classList.toggle("on", k === cur); const b = $(".st-btn", li); if (k === cur) b.setAttribute("aria-current", "step"); else b.removeAttribute("aria-current"); });
      const li = items[cur];
      $(".st-big", show).textContent = String(cur + 1).padStart(2, "0");
      $(".st-title", show).textContent = $(".st-btn b", li).textContent;
      $(".st-desc", show).textContent = $(".st-text", li).textContent;
      show.classList.remove("swap"); void show.offsetWidth; show.classList.add("swap");
      // restart this step's progress bar
      const bar = $(".st-prog i", li); bar.style.animation = "none"; void bar.offsetWidth; bar.style.animation = "";
      schedule();
    };
    const schedule = () => { clearTimeout(timer); if (playing && seen) timer = setTimeout(() => go(cur + 1), 5000); };
    const setPlay = (p) => {
      playing = p; stepper.classList.toggle("run", p && seen);
      playBtn.textContent = p ? "Pause" : "Play"; playBtn.setAttribute("aria-label", p ? "Pause the steps" : "Play the steps");
      if (p) go(cur); else clearTimeout(timer);
    };
    items.forEach((li, k) => $(".st-btn", li).addEventListener("click", () => { setPlay(false); go(k); }));
    $(".st-prev", stepper).addEventListener("click", () => { setPlay(false); go(cur - 1); });
    $(".st-next", stepper).addEventListener("click", () => { setPlay(false); go(cur + 1); });
    playBtn.addEventListener("click", () => setPlay(!playing));
    if (REDUCE) setPlay(false);
    if ("IntersectionObserver" in window) {
      new IntersectionObserver(([e]) => {
        seen = e.isIntersecting;
        if (seen && playing) { stepper.classList.add("run"); go(cur); } else { clearTimeout(timer); stepper.classList.remove("run"); }
      }, { threshold: 0.4 }).observe(stepper);
    }
  }

  // ---------------------------------------------------------------- method finder: six questions → best method, live
  const finder = $(".finder");
  if (finder) {
    const Q = JSON.parse($("#finder-q").textContent), M = JSON.parse($("#finder-m").textContent);
    const bySlug = Object.fromEntries(M.map((m) => [m.slug, m]));
    const current = finder.dataset.current, list = $(".fr-list", finder), match = $(".fr-match", finder);
    const answers = () => Q.map((q) => { const r = $(`input[name="f-${q.key}"]:checked`, finder); return r && { q, o: q.opts.find((o) => o.key === r.value) }; }).filter(Boolean);
    let top = null, picked = [];

    function score() {
      picked = answers();
      $$(".fq-q", finder).forEach((f, i) => f.classList.toggle("done", !!$("input:checked", f)));
      $(".fr-count", finder).textContent = `${picked.length} of ${Q.length} answered`;
      $(".fr-bar", finder).style.setProperty("--p", picked.length / Q.length);
      const res = M.map((m, i) => {
        let s = 0, out = "", pros = [], cons = [];
        picked.forEach(({ o }) => {
          const v = o.pts[m.slug];
          if (typeof v === "string") out = out || v;
          else if (v >= 2 && o.pro) pros.push(o.pro);
          else if (v < 0 && o.con) cons.push(o.con);
          if (typeof v === "number") s += v;
        });
        return { m, i, s, out, pros, cons };
      });
      const ok = res.filter((r) => !r.out).sort((a, b) => b.s - a.s || a.i - b.i);
      const ranked = ok.concat(res.filter((r) => r.out));
      const hi = ok.length ? ok[0].s : 0, lo = ok.length ? Math.min(...ok.map((r) => r.s)) : 0;

      // re-order the list with a little slide (FLIP)
      const first = new Map($$("li", list).map((li) => [li, li.getBoundingClientRect().top]));
      ranked.forEach((r, k) => {
        const li = $(`li[data-slug="${r.m.slug}"]`, list); list.appendChild(li);
        const w = r.out ? 100 : (hi === lo ? 100 : 18 + 82 * (r.s - lo) / (hi - lo));
        li.style.setProperty("--w", (picked.length ? w : 0) + "%");
        li.classList.toggle("out", !!r.out && picked.length > 0); li.classList.toggle("top", k === 0 && picked.length > 0);
        li.classList.toggle("cur", r.m.slug === current);
        $(".fr-l-tag", li).textContent = !picked.length ? "–" : r.out ? "Not suitable" : k === 0 ? "Best match" : r.s >= hi - 2 ? "Good fit" : r.s >= hi - 5 ? "Possible" : "Less suited";
      });
      if (!REDUCE) $$("li", list).forEach((li) => {
        const d = first.get(li) - li.getBoundingClientRect().top;
        if (d) li.animate([{ transform: `translateY(${d}px)` }, { transform: "none" }], { duration: 450, easing: "cubic-bezier(.2,.7,.2,1)" });
      });

      $(".fr-empty", finder).hidden = picked.length > 0; match.hidden = !picked.length;
      if (!picked.length) { top = null; return; }
      const best = ok[0]; top = best.m;
      match.style.setProperty("--a", top.accent);
      const ico = $(".fr-ico img", match); ico.src = top.icon;
      $(".fr-label", match).textContent = picked.length < 3 ? "Best match so far" : "Best match";
      $(".fr-name", match).textContent = top.name;
      const why = $(".fr-why", match); why.innerHTML = "";
      const add = (cls, text) => { const li = document.createElement("li"); li.className = cls; li.textContent = text; why.appendChild(li); };
      best.pros.slice(0, 4).forEach((t) => add("pro", t)); best.cons.slice(0, 2).forEach((t) => add("con", t));
      if (!best.pros.length && !best.cons.length) add("pro", "A good all-round choice for these answers");
      if (picked.length < Q.length) add("con", `Answer ${Q.length - picked.length} more for a sharper match`);
      const here = $(".fr-here", match);
      if (current && bySlug[current]) {
        const me = res.find((r) => r.m.slug === current);
        here.hidden = false; here.classList.toggle("good", top.slug === current);
        here.textContent = top.slug === current ? `✓ ${bySlug[current].name} is a great fit for this order.`
          : me.out ? `${me.out} – for this order, ${top.ask} suits better.` : `For this order, ${top.ask} may suit better than ${bySlug[current].ask}.`;
      } else here.hidden = true;
      const ask = $(".fr-ask", match); ask.dataset.tech = top.db; ask.textContent = `Get a quote for ${top.ask}`;
      const more = $(".fr-more", match); more.href = top.url; more.textContent = `About ${top.ask}`; more.hidden = top.slug === current;
    }
    finder.addEventListener("change", score);
    $(".fr-reset", finder).addEventListener("click", () => { $$("input:checked", finder).forEach((r) => (r.checked = false)); score(); $(".fq input", finder).focus(); });
    // "Get a quote": tick the method in the form and note the answers in the message
    $(".fr-ask", finder).addEventListener("click", () => {
      const msg = $(".enq-form textarea[name=message]"); if (!msg || !picked.length) return;
      const line = "Method finder: " + picked.map(({ o }) => o.label).join(" · ");
      const rest = msg.value.split("\n").filter((l) => !l.startsWith("Method finder:")).join("\n").trim();
      msg.value = (line + (rest ? "\n" + rest : "")).slice(0, 1500); msg.dispatchEvent(new Event("input"));
    });
    score();
  }

  // ---------------------------------------------------------------- method photos: several photos crossfade one after another
  $$(".tech-photo.slides").forEach((fig) => {
    const imgs = $$("img", fig), dots = $$(".ts-dots i", fig); let i = 0, seen = false;
    if ("IntersectionObserver" in window) new IntersectionObserver(([e]) => {
      seen = e.isIntersecting;
      if (seen && !REDUCE) fig.classList.add("go"); // start the slow zoom when the photo comes into view
    }, { threshold: 0.3 }).observe(fig);
    if (!REDUCE) setInterval(() => {
      if (!seen || document.hidden) return;
      const old = imgs[i];
      old.classList.replace("on", "was"); setTimeout(() => old.classList.remove("was"), 1500); // keeps zooming while it fades out
      dots[i] && dots[i].classList.remove("on");
      i = (i + 1) % imgs.length;
      imgs[i].classList.add("on"); dots[i] && dots[i].classList.add("on");
    }, 4500);
  });

  // ---------------------------------------------------------------- photo viewer: tap a showcase or machine photo
  const lb = $(".lb");
  if (lb && lb.showModal) {
    const img = $("img", lb); let group = [], at = 0, sx = null;
    const show = (i) => {
      at = (i + group.length) % group.length; const b = group[at];
      img.src = b.dataset.src; img.alt = b.dataset.cap || ""; img.classList.remove("swap"); void img.offsetWidth; img.classList.add("swap");
      $(".lb-cap", lb).textContent = b.dataset.cap || ""; $(".lb-n", lb).textContent = group.length > 1 ? `${at + 1} / ${group.length}` : "";
      $(".lb-prev", lb).hidden = $(".lb-next", lb).hidden = group.length < 2;
    };
    document.addEventListener("click", (e) => {
      const b = e.target.closest(".folio-open"); if (!b) return;
      const tr = b.closest(".folio-track"); if (tr && tr.dataset.dragged) return;   // the end of a drag, not a tap
      const box = b.closest(".folio, .m-gallery") || document;
      group = $$(".folio-open", box).filter((x) => !x.closest(".clone"));
      show(b.dataset.i !== undefined ? +b.dataset.i : group.indexOf(b));
      lb.showModal(); document.body.classList.add("lb-open");
    });
    lb.addEventListener("close", () => { document.body.classList.remove("lb-open"); const b = group[at]; if (b) b.focus({ preventScroll: true }); });
    $(".lb-x", lb).addEventListener("click", () => lb.close());
    $(".lb-prev", lb).addEventListener("click", () => show(at - 1));
    $(".lb-next", lb).addEventListener("click", () => show(at + 1));
    lb.addEventListener("click", (e) => { if (e.target === lb) lb.close(); });
    lb.addEventListener("keydown", (e) => { if (e.key === "ArrowRight") show(at + 1); if (e.key === "ArrowLeft") show(at - 1); });
    lb.addEventListener("touchstart", (e) => { sx = e.touches[0].clientX; }, { passive: true });
    lb.addEventListener("touchend", (e) => { if (sx === null) return; const dx = e.changedTouches[0].clientX - sx; sx = null; if (Math.abs(dx) > 50) show(at + (dx < 0 ? 1 : -1)); });
  }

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
  const btn = $(".hero-pause", hero);
  const noVideo = () => { hero.classList.add("no-video"); btn.hidden = true; };
  if (navigator.connection && navigator.connection.saveData) { $$("source", video).forEach((x) => x.remove()); video.load(); noVideo(); return; }
  const sources = $$("source", video);
  sources[sources.length - 1].addEventListener("error", noVideo);   // no clip at all → animated brand gradient instead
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
