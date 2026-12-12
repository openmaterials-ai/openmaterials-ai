/* openmaterials.ai shell (spec 2.3 to 2.5): header, footer, theme button, version stamp, copy
   buttons. A page places <div data-site-header></div> (data-variant="app" on the four tool pages)
   and <div data-site-footer></div>, then loads this script. Every page gets the same full-bleed
   header, with the theme button in it. Links resolve against the assets/
   directory the script lives in, so one file serves every page depth. */
(function () {
  'use strict';

  var self = document.currentScript || document.querySelector('script[src*="assets/site.js"]');
  var assets = new URL('.', self.src).href;   // .../assets/
  var root = new URL('..', assets).href;      // the site root
  function site(p) { return /^https?:/.test(p) ? p : new URL(p, root).href; }

  var REPO = 'https://github.com/openmaterials-ai/openmaterials-ai';
  var BLOB = REPO + '/blob/main/';
  // Static fallback, shown until data/version.json answers (or if it cannot be read).
  var VERSION = '4e3fe1491f0e';

  var NAV = [['Map', 'map/'], ['Codes', 'codes/'], ['Playground', 'play/'], ['Guide', 'guide/'], ['Document', 'document/']];
  // The nav item each section marks with aria-current: Map covers the three map views.
  var ACTIVE = { 'map/': 'map/', 'map-3d/': 'map/', 'map-trace/': 'map/', 'codes/': 'codes/', 'play/': 'play/', 'guide/': 'guide/', 'document/': 'document/' };
  var FOOTER = [
    ['Map', [['Map', 'map/'], ['Map in 3D', 'map-3d/'], ['Tracer', 'map-trace/'], ['Playground', 'play/'], ['Learn a paper', 'play/#tab=learn']]],
    ['Evidence', [['Cross-code agreement', 'agreement/'], ['Lineage tour', 'lineage/'], ['Lean', 'lean/'], ['Formalization roadmap', 'lean/roadmap/']]],
    ['Reference', [['Guide', 'guide/'], ['Document', 'document/'], ['PDF', 'openmaterials.pdf'], ['Codes', 'codes/']]],
    ['Project', [['GitHub', REPO], ['Contribute a value', '#contribute'], ['Contribution guide', BLOB + 'CONTRIBUTING.md'], ['Governance', 'governance/'], ['Citation', '#cite']]]
  ];
  var THEMES = [
    ['system', 'System', '<rect x="2" y="3" width="12" height="8" rx="1"/><path d="M6 14h4M8 11v3"/>'],
    ['light', 'Light', '<circle cx="8" cy="8" r="3"/><path d="M8 1v2M8 13v2M1 8h2M13 8h2M3 3l1.5 1.5M11.5 11.5 13 13M3 13l1.5-1.5M11.5 4.5 13 3"/>'],
    ['dark', 'Dark', '<path d="M13 9.5A5.5 5.5 0 1 1 6.5 3 4.5 4.5 0 0 0 13 9.5z"/>']
  ];

  function section() {
    var here = location.href.split('#')[0].split('?')[0];
    return here.indexOf(root) === 0 ? here.slice(root.length).split('/')[0] + '/' : '';
  }
  // The glyph of assets/logo.svg in ink, without its tile (the tile stays on the favicon and the
  // touch icon): two sources through one hidden step into the addressed value.
  function mark() {
    return '<svg class="om-mark" viewBox="8 11 50 36" aria-hidden="true" focusable="false" fill="currentColor">' +
      '<path d="M18.50 21.85 L27.15 27.14 L28.46 25.38 L20.89 18.63 Z"/><path d="M18.92 40.05 L28.33 32.51 L27.08 30.69 L16.66 36.75 Z"/>' +
      '<path d="M34.73 32.94 L39.20 33.94 L40.22 31.76 L36.60 28.96 Z"/><circle cx="16" cy="17.5" r="4.6"/><circle cx="14" cy="41" r="4.6"/>' +
      '<circle cx="31.5" cy="29" r="4.6" fill="none" stroke="currentColor" stroke-width="2.4"/><circle cx="47.5" cy="36.5" r="8.6"/>' +
      '<circle class="om-eye" cx="47.5" cy="36.5" r="3.7"/></svg>openmaterials.ai';
  }
  // One button cycles the theme: system, light, dark. Its icon shows the current choice.
  function themeButton() {
    return '<button class="theme-toggle" type="button" id="om-theme" aria-label="Theme: System">' +
      '<svg viewBox="0 0 16 16" aria-hidden="true" focusable="false">' + THEMES[0][2] + '</svg></button>';
  }

  function header(app) {
    var cur = ACTIVE[section()];
    var links = NAV.map(function (n) {
      return '<a href="' + site(n[1]) + '"' + (n[1] === cur ? ' aria-current="page"' : '') + '>' + n[0] + '</a>';
    }).join('');
    return '<header class="site-header"><div class="wrap">' +
      '<a class="wordmark" href="' + root + '" aria-label="OpenMaterials home">' + mark() + '</a>' +
      '<nav class="site-nav" aria-label="Primary">' + links + '</nav>' +
      '<a class="pill pill--mono at-961" id="om-version" href="' + site('#cite') + '">map ' + VERSION + '</a>' +
      themeButton() +
      '<a class="btn btn--secondary btn--sm" href="' + REPO + '">GitHub</a>' +
      '<details class="menu"><summary class="btn btn--ghost btn--sm">Menu</summary>' +
      '<nav aria-label="Menu">' + links + '<a href="' + REPO + '">GitHub</a></nav></details>' +
      '</div></header>';
  }

  function footer(compact) {
    var legal = '<div class="footer-legal">' +
      '<p>OpenMaterials, by <a href="https://dvnclabs.com">Da Vinci Labs</a> · ' +
      '<a href="' + BLOB + 'LICENSE">Apache 2.0</a> (code) · ' +
      '<a href="' + BLOB + 'LICENSE-DATA">CC BY 4.0</a> (map data) · ' +
      '<a href="' + site('governance/') + '">Governance</a>.</p>' +
      '<p class="footer-privacy">No cookies or analytics. The site stores your theme choice in your browser. The Playground\'s Learn tab sends a paper\'s text through our relay to Anthropic\'s API, see the note on that tab. Hosted on Cloudflare.</p>' +
      '</div>';
    var row = '<div class="footer-row"><span id="om-stamp" class="mono">' + stampHtml(VERSION) + '</span></div>';
    if (compact) {
      return '<footer class="site-footer site-footer--compact"><div class="wrap">' + legal + row + '</div></footer>';
    }
    var groups = FOOTER.map(function (g) {
      return '<div><h2>' + g[0] + '</h2><ul>' + g[1].map(function (l) {
        return '<li><a href="' + site(l[1]) + '">' + l[0] + '</a></li>';
      }).join('') + '</ul></div>';
    }).join('');
    return '<footer class="site-footer"><div class="wrap">' +
      '<div class="footer-dir"><div class="footer-id"><a class="wordmark" href="' + root + '">' + mark() + '</a>' +
      '<p>OpenMaterials is a versioned, content-addressed map of physical quantities and formulas.</p></div>' + groups + '</div>' +
      legal + row + '</div></footer>';
  }
  function stampHtml(v) {
    return 'map <a href="' + site('#cite') + '">' + v + '</a>';
  }

  function wireTheme() {
    var html = document.documentElement, btn = document.getElementById('om-theme');
    if (!btn || !btn.addEventListener) return;
    function index() { var cur = html.dataset.theme || 'system'; for (var i = 0; i < THEMES.length; i++) if (THEMES[i][0] === cur) return i; return 0; }
    function sync() {
      var t = THEMES[index()];
      btn.querySelector('svg').innerHTML = t[2];
      btn.setAttribute('aria-label', 'Theme: ' + t[1]);
      btn.title = 'Theme: ' + t[1];
    }
    btn.addEventListener('click', function () {
      var v = THEMES[(index() + 1) % THEMES.length][0];
      if (v === 'system') delete html.dataset.theme; else html.dataset.theme = v;
      try { if (v === 'system') localStorage.removeItem('theme'); else localStorage.setItem('theme', v); } catch (err) { /* storage blocked: the choice lasts for this view */ }
      sync();
    });
    sync();
  }

  // One fetch of data/version.json fills the header pill and the footer stamp.
  function loadVersion() {
    fetch(site('data/version.json')).then(function (r) { return r.json(); }).then(function (v) {
      var hex = /^[0-9a-f]{12,64}$/;
      if (!v || !hex.test(v.version)) return;
      var v12 = v.version.slice(0, 12);
      var pill = document.getElementById('om-version');
      if (pill) pill.textContent = 'map ' + v12;
      var st = document.getElementById('om-stamp');
      if (st) st.innerHTML = stampHtml(v12);
      bustDocumentLinks(v12);
    }).catch(function () { /* keep the static stamp */ });
  }

  // The PDF sits behind a long edge cache; stamping the map version onto its links makes every
  // new version fetch a fresh copy.
  function bustDocumentLinks(v) {
    var links = document.querySelectorAll('a[href$="openmaterials.pdf"]');
    for (var i = 0; i < links.length; i++) links[i].href += '?v=' + v;
  }

  // A Copy button on every code block head; it reads "Copied" for 1.5 s.
  function wireCopy() {
    var heads = document.querySelectorAll('.code > figcaption, .snippet-head, .recipe-head');
    Array.prototype.forEach.call(heads, function (head) {
      var pre = head.parentNode.querySelector('pre');
      if (!pre || head.querySelector('.copy')) return;
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'btn btn--ghost btn--sm copy';
      b.setAttribute('aria-live', 'polite');
      b.textContent = 'Copy';
      b.addEventListener('click', function () {
        if (!navigator.clipboard) return;
        navigator.clipboard.writeText(pre.textContent).then(function () {
          b.textContent = 'Copied';
          setTimeout(function () { b.textContent = 'Copy'; }, 1500);
        }, function () {});
      });
      head.appendChild(b);
    });
  }

  function mount() {
    var h = document.querySelector('[data-site-header]');
    if (h) h.innerHTML = header(h.getAttribute('data-variant') === 'app');
    var f = document.querySelector('[data-site-footer]');
    if (f) f.innerHTML = footer(!!(f.getAttribute && f.getAttribute('data-variant') === 'compact'));
    var menu = document.querySelector('.menu');
    if (menu) menu.addEventListener('click', function (e) { if (e.target.closest('a')) menu.open = false; });
    wireTheme();
    wireCopy();
    loadVersion();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mount);
  else mount();
})();
