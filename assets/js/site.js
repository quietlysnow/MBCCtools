/* MBCCtools 站点脚本 —— 无依赖 */
(function () {
  "use strict";

  var REPO = "quietlysnow/MBCCtools";
  var API = "https://api.github.com/repos/" + REPO;
  var CACHE_KEY = "mbcc-gh-cache-v1";
  var CACHE_TTL = 10 * 60 * 1000;

  /* ---------- 滚动时给导航加背景 ---------- */
  var nav = document.getElementById("nav");
  if (nav) {
    var onScroll = function () { nav.classList.toggle("is-stuck", window.scrollY > 8); };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
  }

  /* ---------- 移动端菜单 ---------- */
  var burger = document.getElementById("burger");
  var menu = document.getElementById("mobile-menu");
  if (burger && menu) {
    var setOpen = function (open) {
      menu.classList.toggle("is-open", open);
      burger.setAttribute("aria-expanded", String(open));
      document.body.style.overflow = open ? "hidden" : "";
    };
    burger.addEventListener("click", function () { setOpen(!menu.classList.contains("is-open")); });
    Array.prototype.forEach.call(menu.querySelectorAll("a"), function (a) {
      a.addEventListener("click", function () { setOpen(false); });
    });
    window.addEventListener("keydown", function (e) { if (e.key === "Escape") setOpen(false); });
    window.addEventListener("resize", function () { if (window.innerWidth > 760) setOpen(false); });
  }

  /* ---------- 年份 ---------- */
  Array.prototype.forEach.call(document.querySelectorAll("[data-year]"), function (el) {
    el.textContent = String(new Date().getFullYear());
  });

  /* ---------- 进场动画 ---------- */
  var revealEls = Array.prototype.slice.call(document.querySelectorAll(".reveal"));
  document.querySelectorAll(".cards .card, .notes .note, .steps .step").forEach(function (el, i) {
    if (!el.classList.contains("reveal")) el.classList.add("reveal");
    el.dataset.delay = String(Math.min(i, 5) * 55);
  });
  revealEls = Array.prototype.slice.call(document.querySelectorAll(".reveal"));
  if (revealEls.length) {
    if (!("IntersectionObserver" in window)) {
      revealEls.forEach(function (el) { el.classList.add("is-in"); });
    } else {
      var io = new IntersectionObserver(function (entries) {
        entries.forEach(function (entry) {
          if (!entry.isIntersecting) return;
          var el = entry.target;
          el.style.transitionDelay = (el.dataset.delay || 0) + "ms";
          el.classList.add("is-in");
          io.unobserve(el);
        });
      }, { rootMargin: "0px 0px -8% 0px", threshold: 0.06 });
      revealEls.forEach(function (el) { io.observe(el); });
    }
  }

  /* ---------- 内页目录高亮 ---------- */
  var tocLinks = Array.prototype.slice.call(document.querySelectorAll("[data-toc]"));
  if (tocLinks.length && "IntersectionObserver" in window) {
    var map = {};
    tocLinks.forEach(function (a) { map[a.dataset.toc] = a; });
    var spy = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        var link = map[entry.target.id];
        if (!link) return;
        if (entry.isIntersecting) {
          tocLinks.forEach(function (a) { a.classList.remove("is-active"); });
          link.classList.add("is-active");
        }
      });
    }, { rootMargin: "-12% 0px -62% 0px" });
    Array.prototype.forEach.call(document.querySelectorAll(".prose h2[id]"), function (h) { spy.observe(h); });
  }

  /* ---------- FAQ 搜索 ---------- */
  var filterInput = document.getElementById("faq-filter");
  if (filterInput) {
    var items = Array.prototype.slice.call(document.querySelectorAll("[data-faq]"));
    var groups = Array.prototype.slice.call(document.querySelectorAll(".faq-group"));
    var count = document.getElementById("faq-count");
    var empty = document.getElementById("faq-empty");
    var total = items.length;
    if (count) count.textContent = total + " 个问题";
    filterInput.addEventListener("input", function () {
      var q = filterInput.value.trim().toLowerCase();
      var hits = 0;
      items.forEach(function (el) {
        var match = !q || el.textContent.toLowerCase().indexOf(q) !== -1;
        el.hidden = !match;
        if (match) hits += 1;
        el.open = !!q && match;
      });
      groups.forEach(function (g) {
        var visible = Array.prototype.some.call(g.querySelectorAll("[data-faq]"), function (el) { return !el.hidden; });
        g.hidden = !visible;
      });
      if (empty) empty.hidden = hits > 0;
      if (count) count.textContent = q ? hits + " / " + total : total + " 个问题";
    });
  }

  /* ---------- 工具函数 ---------- */
  function esc(s) {
    return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }

  function inline(s) {
    var t = esc(s);
    t = t.replace(/\[([^\]]+)\]\((https?:[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
    t = t.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    t = t.replace(/\*\(([^)]+)\)\*/g, "<strong>$1</strong>");
    t = t.replace(/@[A-Za-z0-9_-]+/g, "");
    return t.replace(/\s+$/, "");
  }

  function cleanTitle(s) {
    var chars = Array.from(String(s));
    var i = 0;
    while (i < chars.length) {
      var c = chars[i].codePointAt(0);
      if ((c >= 48 && c <= 57) || (c >= 65 && c <= 90) || (c >= 97 && c <= 122) || c >= 0x2e80) break;
      i += 1;
    }
    return chars.slice(i).join("").trim();
  }

  function fmtDate(iso) {
    var d = new Date(iso);
    if (isNaN(d.getTime())) return "";
    var p = function (n) { return String(n).padStart(2, "0"); };
    return d.getFullYear() + "-" + p(d.getMonth() + 1) + "-" + p(d.getDate());
  }

  function fmtSize(bytes) {
    if (!bytes) return "";
    var mb = bytes / (1024 * 1024);
    return mb >= 1024 ? (mb / 1024).toFixed(1) + " GB" : Math.round(mb) + " MB";
  }

  function fmtStars(n) {
    if (n >= 1000) {
      var s = (n / 1000).toFixed(1);
      if (s.slice(-2) === ".0") s = s.slice(0, -2);
      return s + "k";
    }
    return String(n);
  }

  function renderReleaseBody(md) {
    var lines = String(md || "").split("\n");
    var html = "";
    var inList = false;
    lines.forEach(function (raw) {
      var line = raw.trim();
      if (!line) return;
      if (line.indexOf("## ") === 0) return;
      if (line.indexOf("### ") === 0) {
        if (inList) { html += "</ul>"; inList = false; }
        var title = cleanTitle(line.slice(4));
        if (/^release$/i.test(title)) return;
        if (!title) return;
        html += '<p class="release__sec">' + esc(title) + "</p>";
        return;
      }
      if (line.indexOf("- ") === 0) {
        var item = line.slice(2);
        if (/mirrorchyan|Mirror酱 CDK/i.test(item)) return;
        if (!inList) { html += "<ul>"; inList = true; }
        html += "<li>" + inline(item) + "</li>";
        return;
      }
      if (inList) { html += "</ul>"; inList = false; }
      if (/mirrorchyan\.com|Mirror酱 CDK/i.test(line)) return;
      html += "<p>" + inline(line) + "</p>";
    });
    if (inList) html += "</ul>";
    return html;
  }

  /* ---------- GitHub 数据 ---------- */
  function readCache() {
    try {
      var raw = sessionStorage.getItem(CACHE_KEY);
      if (!raw) return null;
      var data = JSON.parse(raw);
      if (!data || Date.now() - data.t > CACHE_TTL) return null;
      return data;
    } catch (e) { return null; }
  }

  function writeCache(data) {
    try {
      data.t = Date.now();
      sessionStorage.setItem(CACHE_KEY, JSON.stringify(data));
    } catch (e) {}
  }

  function applyStars(stars) {
    if (typeof stars !== "number") return;
    Array.prototype.forEach.call(document.querySelectorAll("[data-gh-stars]"), function (el) {
      el.textContent = fmtStars(stars);
    });
    Array.prototype.forEach.call(document.querySelectorAll("[data-gh-stars-text]"), function (el) {
      el.innerHTML = fmtStars(stars) + "<i>★</i>";
    });
  }

  function assetMatcher(key) {
    if (key === "win-x64") return /win-x86_64/i;
    if (key === "win-arm") return /win-aarch64/i;
    if (key === "mac-x64") return /macos-x86_64/i;
    if (key === "mac-arm") return /macos-aarch64/i;
    return null;
  }

  function applyRelease(rel) {
    if (!rel) return;
    var version = rel.tag_name || "";
    Array.prototype.forEach.call(document.querySelectorAll("[data-release-version]"), function (el) {
      el.textContent = version;
    });
    var date = fmtDate(rel.published_at);
    Array.prototype.forEach.call(document.querySelectorAll("[data-release-date]"), function (el) {
      el.textContent = date;
    });
    var assets = rel.assets || [];
    Array.prototype.forEach.call(document.querySelectorAll("[data-asset]"), function (el) {
      var re = assetMatcher(el.dataset.asset);
      if (!re) return;
      var asset = null;
      for (var i = 0; i < assets.length; i += 1) {
        if (re.test(assets[i].name)) { asset = assets[i]; break; }
      }
      if (!asset) return;
      el.href = asset.browser_download_url;
      var sub = el.querySelector("[data-sub]");
      if (sub && asset.size) {
        var base = sub.dataset.sub || sub.textContent;
        sub.textContent = base + " · " + fmtSize(asset.size);
      }
    });
  }

  function renderChangelog(rels) {
    var host = document.getElementById("release-list");
    if (!host || !rels || !rels.length) return;
    host.innerHTML = rels.map(function (rel, i) {
      var version = esc(rel.tag_name || "");
      var badge = i === 0 ? '<span class="release__tag">最新</span>' : "";
      var dl = i === 0 ? ' <a class="release__dl" href="download.html">下载</a>' : "";
      return '<article class="release"><div class="release__head"><span class="release__ver">' + version +
        "</span>" + badge + '<span class="release__date">' + fmtDate(rel.published_at) + "</span>" + dl +
        "</div>" + renderReleaseBody(rel.body) + "</article>";
    }).join("");
  }

  function loadGitHub() {
    var hasChangelog = !!document.getElementById("release-list");
    var cached = readCache();
    if (cached) {
      applyStars(cached.stars);
      if (cached.release) applyRelease(cached.release);
      if (hasChangelog && cached.releases) renderChangelog(cached.releases);
      return;
    }
    var out = {};
    var headers = { Accept: "application/vnd.github+json" };
    fetch(API, { headers: headers })
      .then(function (res) { return res.ok ? res.json() : null; })
      .then(function (repo) {
        if (!repo) return;
        out.stars = repo.stargazers_count;
        applyStars(out.stars);
      })
      .catch(function () {})
      .then(function () {
        return fetch(API + "/releases?per_page=" + (hasChangelog ? 10 : 1), { headers: headers });
      })
      .then(function (res) { return res && res.ok ? res.json() : null; })
      .then(function (rels) {
        if (!rels || !rels.length) return;
        out.release = rels[0];
        out.releases = rels;
        applyRelease(rels[0]);
        if (hasChangelog) renderChangelog(rels);
        writeCache(out);
      })
      .catch(function () {
        var status = document.getElementById("release-status");
        if (status) status.textContent = "（GitHub 暂时连不上，上面显示的是随站点打包的快照。）";
      });
  }

  loadGitHub();
})();