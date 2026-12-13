// Pure logic for the /l/<id> permalink route: DOM-free and fetch-free so
// node:test exercises it against the real committed instances.json. The
// Worker (index.js) supplies the data; nothing here fabricates a record.

const SHA256_RE = /^[0-9a-f]{64}$/;
// A short id is a PREFIX of the full sha256, git-style: at least 8 hex chars
// so a handle is never guessy, displayed at 12 (the UI's prefix convention).
const PREFIX_MIN = 8;
const PREFIX_RE = new RegExp(`^[0-9a-f]{${PREFIX_MIN},64}$`);

// Validate and normalize a candidate hash from the path. Returns the
// lowercase hash or null when malformed (a malformed hash is rejected
// before any data is fetched).
function parseHash(segment) {
  const h = String(segment == null ? "" : segment).trim().toLowerCase();
  return SHA256_RE.test(h) ? h : null;
}

// Validate a full id OR a short prefix (>= PREFIX_MIN hex chars).
function parsePrefix(segment) {
  const h = String(segment == null ? "" : segment).trim().toLowerCase();
  return PREFIX_RE.test(h) ? h : null;
}

// Find the flat projection entry whose canonical id equals the hash.
// {ok: true, entry} or {ok: false}. Never invents an entry.
function resolveId(instances, hash) {
  const list = Array.isArray(instances) ? instances : [];
  for (const entry of list) {
    if (entry && entry.id === hash) return { ok: true, entry };
  }
  return { ok: false };
}

// Resolve a full id or prefix against the projection, git-style.
// {ok: true, entry} on a unique match; {ok: false, ambiguous: [ids...]} when
// the prefix names several (never a guess); {ok: false} on none.
function resolvePrefix(instances, prefix) {
  const list = Array.isArray(instances) ? instances : [];
  const matches = [];
  for (const entry of list) {
    if (entry && typeof entry.id === "string" && entry.id.startsWith(prefix)) {
      matches.push(entry);
      if (matches.length > 8) break;
    }
  }
  if (matches.length === 1) return { ok: true, entry: matches[0] };
  if (matches.length > 1) return { ok: false, ambiguous: matches.map((e) => e.id) };
  return { ok: false };
}

// Python's html.escape(quote=True), so these pages escape exactly as the
// static /i/ stubs do.
const esc = (s) =>
  String(s == null ? "" : s).replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#x27;" })[c]
  );

// "ThermalConductivity[bte_solver=rta]" -> "Thermal conductivity"; an
// all-caps token (ZT) keeps its case.
function humanProperty(variable) {
  const base = String(variable || "").replace(/\[.*$/, "");
  const words = base.replace(/([a-z0-9])([A-Z])/g, "$1 $2").split(" ")
    .map((t) => (t !== t.toLowerCase() && t === t.toUpperCase() ? t : t.toLowerCase()))
    .join(" ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}

// The datasheet's fmtSig: six significant digits, printed as JS prints numbers.
const sig = (v) =>
  typeof v === "number" && isFinite(v) ? String(Number(v.toPrecision(6))) : String(v);

// Unwrap a string or structured {name, formula, ...} material without ever
// producing "[object Object]".
function materialName(mat) {
  if (mat == null) return "";
  if (typeof mat === "object") return String(mat.name || mat.formula || "");
  return String(mat);
}

// Parse bibliographic citation, DOI, and arXiv id from a record's source.detail,
// matching omai/map_data.py:_source_parts and docs/assets/sources.js:parts.
function sourceParts(detail) {
  const d = String(detail == null ? "" : detail)
    .replace(/\s+/g, " ")
    .replace(/ ?\[[A-Z]{2,}[^\]]*\]/g, "")
    .trim();
  const mDoi = /\bdoi:\s*(10\.[^\s;,]+[^\s;,.])/i.exec(d);
  const mArx = /\barXiv:\s*([^\s;,]+[^\s;,.])/i.exec(d);
  const doi = mDoi ? mDoi[1] : "";
  const arxiv = mArx ? mArx[1] : "";
  let cite = "";
  const m = /^(.+?) ?\(([^()]*\bp\. ?\d+[^()]*)\)\.? (.+)$/.exec(d);
  if (m) {
    cite = m[3].replace(/,? (?:doi|arXiv):.*$/, "").replace(/\.+$/, "");
  } else {
    const dNoDoi = doi ? d.replace(/,? ?\bdoi:\s*10\.[^\s;,]+[^\s;,.]/i, "") : d;
    const m2 = /^([^;()]*\(\d{4}\))(?:; (.*))?$/.exec(dNoDoi);
    if (m2) cite = m2[1];
  }
  return { cite, doi, arxiv };
}

function sourceCitation(src) {
  const ref = String((src && src.ref) || "");
  const { cite, doi, arxiv } = sourceParts(src && src.detail);
  if (cite) {
    const suffix = doi ? `, doi:${doi}` : arxiv ? `, arXiv:${arxiv}` : "";
    return { label: cite + suffix, cite, doi, arxiv };
  }
  const cleanRef = ref.startsWith("paper:") ? ref.slice(6) : ref;
  return { label: cleanRef, cite: "", doi, arxiv };
}

// Shared styled page shell for Worker-rendered HTML pages (/l/<ref>, 404, 300, 409).
function workerShellHTML({ title, headExtra = "", body }) {
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${esc(title)}</title>
<meta name="theme-color" content="#F4F1EA" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#0F0E0C" media="(prefers-color-scheme: dark)">
${headExtra}<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/favicon.ico" sizes="any">
<link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">
<script>try{const t=localStorage.getItem('theme');if(t==='light'||t==='dark')document.documentElement.dataset.theme=t}catch{}</script>
<link rel="stylesheet" href="/assets/site.css">
</head>
<body>
<a class="skip-link" href="#main">Skip to content</a>
<div data-site-header></div>
<main class="frame" id="main">
${body}
</main>
<div data-site-footer data-variant="compact"></div>
<script src="/assets/site.js"></script>
</body>
</html>
`;
}

// The server-rendered shell for a resolved permalink: real OG metadata so
// the link unfurls with the value it names, then an immediate client
// redirect to the playground datasheet (the one renderer; this shell never
// duplicates it). Everything shown comes from the committed entry. The title,
// description, share image, and paragraph mirror build_share_stubs in
// omai/map_data.py field for field, fallbacks included, so /l/<id> and
// /i/<id>/ name a value with the same bytes, and the canonical link is the
// static /i/<id>/ page.
function permalinkHTML(entry, origin) {
  const prop = humanProperty(entry.variable) || "Property";
  const matName = materialName(entry.material);
  const name = `${prop}${matName ? " of " + matName : ""}`;
  let value = "";
  if (entry.value != null) {
    value = sig(entry.value);
    if (typeof entry.uncertainty === "number") value += ` \u00b1 ${sig(entry.uncertainty)}`;
    if (entry.units) value += ` ${entry.units}`;
  }
  // Name and value together, so no two pages share a title.
  const title = value ? `${name}: ${value} | OpenMaterials` : `${name} | OpenMaterials`;
  const src = entry.source || {};
  const kind = String(src.kind || "");
  const { label: srcLabel, cite: srcCite } = sourceCitation(src);
  const srcFact = srcCite ? srcLabel : (srcLabel ? `source ${srcLabel}` : "");
  const facts = [kind, srcFact].filter(Boolean).join(", ");
  const said = (value || "This value") + (facts ? ` (${facts})` : "");
  const desc = `${said} is a committed value on the OpenMaterials map.`;
  const target = `${origin}/play/#id=${entry.id}`;
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>${esc(title)}</title>
<meta property="og:type" content="website">
<meta property="og:site_name" content="openmaterials.ai">
<meta property="og:title" content="${esc(title)}">
<meta property="og:description" content="${esc(desc)}">
<meta property="og:image" content="https://openmaterials.ai/assets/og.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="The openmaterials.ai mark and wordmark above the line &quot;A versioned map of physics.&quot; A smaller line gives the licenses: map data CC BY 4.0 and code Apache 2.0.">
<meta name="twitter:card" content="summary_large_image">
<link rel="canonical" href="${esc(origin)}/i/${entry.id}/">
<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">
<meta http-equiv="refresh" content="0;url=${esc(target)}">
</head>
<body>
<p>${esc(name)}: ${esc(said)}.</p>
<p><a id="om-go" href="${esc(target)}">Open the datasheet</a></p>
<script>location.replace(document.getElementById('om-go').href);</script>
</body>
</html>
`;
}

// The empty state: names the hash verbatim, links to the map,
// fabricates nothing.
function notFoundHTML(hash, origin) {
  return workerShellHTML({
    title: "No committed value | OpenMaterials",
    headExtra: `<meta name="robots" content="noindex">\n`,
    body: `<header class="page-head">
<p class="crumb"><a href="/map/">Map</a> / Record</p>
<h1>No committed value</h1>
<p class="lede">No committed value carries the id <code>${esc(hash)}</code> on this map version. The id may belong to a value not yet committed, or to a different map.</p>
<div class="cta-row"><a class="btn btn--primary btn--sm" href="${esc(origin)}/map/">Open the map</a></div>
</header>`,
  });
}

// The fork for an ambiguous prefix: name every match, pick nothing.
function ambiguousHTML(prefix, ids, origin) {
  const rows = ids
    .map((id) => `<li><a href="${esc(origin)}/l/${esc(id)}"><code>${esc(id.slice(0, 12))}</code></a></li>`)
    .join("");
  return workerShellHTML({
    title: "Ambiguous id | OpenMaterials",
    headExtra: `<meta name="robots" content="noindex">\n`,
    body: `<header class="page-head">
<p class="crumb"><a href="/map/">Map</a> / Record</p>
<h1>Ambiguous id</h1>
<p class="lede">The prefix <code>${esc(prefix)}</code> names more than one committed value.</p>
</header>
<section><ul class="source-list">${rows}</ul></section>`,
  });
}

export {
  parseHash, parsePrefix, resolveId, resolvePrefix,
  permalinkHTML, notFoundHTML, ambiguousHTML, humanProperty, PREFIX_MIN,
};

// ---- source-first identifiers (the paper goes first in the URL) ----------
// /l/<scheme:ref> lists a source's committed values; /l/<scheme:ref>/<hash
// prefix> names one value WITH a mechanical consistency check: the visible
// namespace must match the id's own in-hash source, so a speaking identifier
// can never lie. Bare /l/<hash> stays the plain short form (values without an
// in-hash source have no namespace to speak).
const SOURCE_REF_RE = /^[a-z][a-z0-9+.-]*:.+$/;

// Split the path after /l/ into {hash} | {ref} | {ref, hash} | null.
// A DOI ref may itself contain slashes, so the hash is only split off when
// the LAST segment parses as one and the rest still parses as a ref.
function parseLPath(rest) {
  const p = String(rest == null ? "" : rest).replace(/\/$/, "");
  const bare = parsePrefix(p);
  if (bare) return { hash: bare };
  if (!p.includes("/")) return SOURCE_REF_RE.test(p) ? { ref: p } : null;
  const i = p.lastIndexOf("/");
  const head = p.slice(0, i), tail = parsePrefix(p.slice(i + 1));
  if (tail && SOURCE_REF_RE.test(head)) return { ref: head, hash: tail };
  return SOURCE_REF_RE.test(p) ? { ref: p } : null;
}

const entrySourceRef = (e) =>
  e && e.source && typeof e.source.ref === "string" && SOURCE_REF_RE.test(e.source.ref)
    ? e.source.ref : null;

function entriesBySource(instances, ref) {
  return (Array.isArray(instances) ? instances : []).filter((e) => entrySourceRef(e) === ref);
}

// The source page: one paper's (or dataset's) committed family, each value a
// short-id row. Built only from the committed projection.
function sourceListingHTML(ref, entries, origin) {
  const n = entries.length;
  const rows = entries.map((e) => {
    const short = e.id.slice(0, 12);
    const matName = materialName(e.material);
    const label = `${humanProperty(e.variable)}${matName ? " of " + matName : ""}`;
    const val = e.value != null ? `${sig(e.value)}${e.units ? " " + e.units : ""}` : "";
    return `<li><a href="${esc(origin)}/l/${short}"><code>${short}</code></a> <span>${esc(label)}</span>${val ? ` <span class="mono">${esc(val)}</span>` : ""}</li>`;
  }).join("");
  const firstCite = entries.map((e) => sourceCitation(e.source).label).find(Boolean);
  const heading = firstCite || ref;
  const title = `${heading} | OpenMaterials`;
  const desc = `${n} committed value${n === 1 ? "" : "s"} from ${heading} on the OpenMaterials map.`;
  const headExtra = `<meta property="og:type" content="website">
<meta property="og:site_name" content="openmaterials.ai">
<meta property="og:title" content="${esc(title)}">
<meta name="description" content="${esc(desc)}">
<meta property="og:description" content="${esc(desc)}">
<meta name="twitter:card" content="summary">
<link rel="canonical" href="${esc(origin)}/l/${esc(ref)}">
`;
  return workerShellHTML({
    title,
    headExtra,
    body: `<header class="page-head">
<p class="crumb"><a href="/map/">Map</a> / Source · <code>${esc(ref)}</code></p>
<h1>${esc(heading)}</h1>
<p class="lede">${esc(desc)}</p>
</header>
<section><ul class="source-list">${rows}</ul></section>`,
  });
}

function sourceEmptyHTML(ref, origin) {
  return workerShellHTML({
    title: "No committed values | OpenMaterials",
    headExtra: `<meta name="robots" content="noindex">\n`,
    body: `<header class="page-head">
<p class="crumb"><a href="/map/">Map</a> / Source</p>
<h1>No committed values</h1>
<p class="lede">No committed value carries the source <code>${esc(ref)}</code> on this map version.</p>
<div class="cta-row"><a class="btn btn--primary btn--sm" href="${esc(origin)}/map/">Open the map</a></div>
</header>`,
  });
}

// The namespace check for the speaking form: the namespace in the URL must be
// the id's own in-hash source.
function sourceMismatchHTML(claimedRef, entry, origin) {
  const actual = entrySourceRef(entry);
  const url = `${origin}/i/${entry.id}/`;
  return workerShellHTML({
    title: "Source mismatch | OpenMaterials",
    headExtra: `<meta name="robots" content="noindex">\n`,
    body: `<header class="page-head">
<p class="crumb"><a href="/map/">Map</a> / Record</p>
<h1>Source mismatch</h1>
<p class="lede">The value <code>${esc(entry.id.slice(0, 12))}</code> does not belong to <code>${esc(claimedRef)}</code>${actual ? `; its committed source is <code>${esc(actual)}</code>` : `; it carries no in-hash source`}. The canonical link is <a href="${esc(url)}">${esc(url)}</a>.</p>
</header>`,
  });
}

export { parseLPath, entriesBySource, entrySourceRef, sourceListingHTML, sourceEmptyHTML, sourceMismatchHTML, materialName, workerShellHTML };
