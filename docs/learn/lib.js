// Pure, DOM-free logic for the Learn-a-paper view. Shared by the browser and Node tests.
(function (root) {
  'use strict';

  var FLOAT_DECIMALS = 6;
  var ROUNDED_LINEAGE_KEYS = { conditions: 1, params: 1, hyperparameters: 1, values: 1 };
  var SCHEME_RE = /^[a-z][a-z0-9+.-]*:.+$/i;

  // Compact pure-JS SHA-256 (UTF-8 input -> 64 lowercase hex), synchronous so
  // LearnLib.buildInstance works identically in browsers and Node with zero deps.
  var SHA256_K = [
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2
  ];

  function utf8Bytes(str) {
    if (typeof TextEncoder !== 'undefined') return Array.from(new TextEncoder().encode(str));
    var out = [];
    for (var i = 0; i < str.length; i++) {
      var c = str.charCodeAt(i);
      if (c < 0x80) out.push(c);
      else if (c < 0x800) out.push(0xc0 | (c >> 6), 0x80 | (c & 0x3f));
      else if (c >= 0xd800 && c <= 0xdbff && i + 1 < str.length) {
        var cp = 0x10000 + (((c & 0x3ff) << 10) | (str.charCodeAt(++i) & 0x3ff));
        out.push(0xf0 | (cp >> 18), 0x80 | ((cp >> 12) & 0x3f), 0x80 | ((cp >> 6) & 0x3f), 0x80 | (cp & 0x3f));
      } else out.push(0xe0 | (c >> 12), 0x80 | ((c >> 6) & 0x3f), 0x80 | (c & 0x3f));
    }
    return out;
  }

  function sha256Hex(str) {
    var bytes = utf8Bytes(str);
    var bitLen = bytes.length * 8;
    bytes.push(0x80);
    while ((bytes.length % 64) !== 56) bytes.push(0);
    var hi = Math.floor(bitLen / 0x100000000);
    var lo = bitLen >>> 0;
    bytes.push((hi >>> 24) & 0xff, (hi >>> 16) & 0xff, (hi >>> 8) & 0xff, hi & 0xff,
               (lo >>> 24) & 0xff, (lo >>> 16) & 0xff, (lo >>> 8) & 0xff, lo & 0xff);

    var h0 = 0x6a09e667, h1 = 0xbb67ae85, h2 = 0x3c6ef372, h3 = 0xa54ff53a;
    var h4 = 0x510e527f, h5 = 0x9b05688c, h6 = 0x1f83d9ab, h7 = 0x5be0cd19;
    var w = new Int32Array(64);
    for (var i = 0; i < bytes.length; i += 64) {
      for (var j = 0; j < 16; j++) {
        w[j] = (bytes[i + j * 4] << 24) | (bytes[i + j * 4 + 1] << 16) |
               (bytes[i + j * 4 + 2] << 8) | bytes[i + j * 4 + 3];
      }
      for (var j2 = 16; j2 < 64; j2++) {
        var s0 = ((w[j2 - 15] >>> 7) | (w[j2 - 15] << 25)) ^ ((w[j2 - 15] >>> 18) | (w[j2 - 15] << 14)) ^ (w[j2 - 15] >>> 3);
        var s1 = ((w[j2 - 2] >>> 17) | (w[j2 - 2] << 15)) ^ ((w[j2 - 2] >>> 19) | (w[j2 - 2] << 13)) ^ (w[j2 - 2] >>> 10);
        w[j2] = (w[j2 - 16] + s0 + w[j2 - 7] + s1) | 0;
      }
      var a = h0, b = h1, c = h2, d = h3, e = h4, f = h5, g = h6, h = h7;
      for (var r = 0; r < 64; r++) {
        var S1 = ((e >>> 6) | (e << 26)) ^ ((e >>> 11) | (e << 21)) ^ ((e >>> 25) | (e << 7));
        var ch = (e & f) ^ (~e & g);
        var t1 = (h + S1 + ch + SHA256_K[r] + w[r]) | 0;
        var S0 = ((a >>> 2) | (a << 30)) ^ ((a >>> 13) | (a << 19)) ^ ((a >>> 22) | (a << 10));
        var maj = (a & b) ^ (a & c) ^ (b & c);
        var t2 = (S0 + maj) | 0;
        h = g; g = f; f = e; e = (d + t1) | 0;
        d = c; c = b; b = a; a = (t1 + t2) | 0;
      }
      h0 = (h0 + a) | 0; h1 = (h1 + b) | 0; h2 = (h2 + c) | 0; h3 = (h3 + d) | 0;
      h4 = (h4 + e) | 0; h5 = (h5 + f) | 0; h6 = (h6 + g) | 0; h7 = (h7 + h) | 0;
    }
    var hs = [h0, h1, h2, h3, h4, h5, h6, h7];
    var hex = '';
    for (var k = 0; k < hs.length; k++) hex += ('00000000' + (hs[k] >>> 0).toString(16)).slice(-8);
    return hex;
  }

  function roundFloats(obj) {
    if (typeof obj === 'boolean' || obj === null || obj === undefined) return obj;
    if (typeof obj === 'number') {
      if (!isFinite(obj) || Math.floor(obj) === obj) return obj;
      var scale = Math.pow(10, FLOAT_DECIMALS);
      return Math.round(obj * scale) / scale;
    }
    if (Array.isArray(obj)) return obj.map(roundFloats);
    if (typeof obj === 'object') {
      var out = {};
      Object.keys(obj).forEach(function (k) { out[k] = roundFloats(obj[k]); });
      return out;
    }
    return obj;
  }

  function canonicalJson(val) {
    if (val === null) return 'null';
    if (typeof val === 'boolean' || typeof val === 'number') return JSON.stringify(val);
    if (typeof val === 'string') {
      return JSON.stringify(val).replace(/[\u0080-\uffff]/g, function (ch) {
        return '\\u' + ('0000' + ch.charCodeAt(0).toString(16)).slice(-4);
      });
    }
    if (Array.isArray(val)) return '[' + val.map(canonicalJson).join(',') + ']';
    if (typeof val === 'object') {
      var keys = Object.keys(val).filter(function (k) { return val[k] !== undefined; }).sort();
      return '{' + keys.map(function (k) { return canonicalJson(k) + ':' + canonicalJson(val[k]); }).join(',') + '}';
    }
    return 'null';
  }

  // Canonical lineage id matching omai.lineages.lineage_id.
  function lineageId(lineage) {
    var norm = {};
    if (lineage && typeof lineage === 'object' && !Array.isArray(lineage)) {
      Object.keys(lineage).forEach(function (k) {
        norm[k] = ROUNDED_LINEAGE_KEYS[k] ? roundFloats(lineage[k]) : lineage[k];
      });
    } else {
      norm = lineage;
    }
    return sha256Hex(canonicalJson(norm));
  }

  function formatScalar(v) {
    if (v === null || v === undefined) return '';
    if (typeof v === 'object') return formatConditions(v);
    return String(v);
  }

  // Human-readable formatting for value-instance conditions (strings, objects
  // like {"T": 300, "T_unit": "K"}, nested objects, or arrays). Never emits
  // "[object Object]".
  function formatConditions(cond) {
    if (cond === null || cond === undefined || cond === '') return '';
    if (typeof cond === 'string') return cond.trim();
    if (typeof cond === 'number' || typeof cond === 'boolean') return String(cond);
    if (Array.isArray(cond)) return cond.map(formatConditions).filter(Boolean).join(', ');
    if (typeof cond === 'object') {
      if (cond.value !== undefined && cond.value !== null && typeof cond.unit === 'string' && cond.unit.trim()) {
        return String(cond.value) + ' ' + cond.unit.trim();
      }
      var keys = Object.keys(cond);
      var consumed = {};
      var parts = [];
      keys.forEach(function (k) {
        if (consumed[k]) return;
        if (/_unit$/.test(k) && Object.prototype.hasOwnProperty.call(cond, k.slice(0, -5))) return;
        var v = cond[k];
        if (v === null || v === undefined || v === '') return;
        var unitKey = k + '_unit';
        var pairedUnit = Object.prototype.hasOwnProperty.call(cond, unitKey) &&
          typeof cond[unitKey] === 'string' && cond[unitKey].trim()
          ? cond[unitKey].trim() : '';
        if (pairedUnit) consumed[unitKey] = true;
        var valStr;
        if (Array.isArray(v)) {
          valStr = v.map(formatScalar).filter(Boolean).join(', ');
        } else if (typeof v === 'object') {
          valStr = formatConditions(v);
        } else if (pairedUnit) {
          valStr = String(v) + ' ' + pairedUnit;
        } else if (k === 'T' && typeof v === 'number') {
          valStr = v + ' K';
        } else {
          valStr = String(v);
        }
        if (valStr !== '') parts.push(k + ' = ' + valStr);
      });
      return parts.join(' \u00b7 ');
    }
    return '';
  }

  function normalizeConditions(cond) {
    if (!cond) return {};
    if (typeof cond === 'object' && !Array.isArray(cond)) {
      var copy = {};
      Object.keys(cond).forEach(function (k) {
        if (cond[k] !== undefined && cond[k] !== null && cond[k] !== '') copy[k] = cond[k];
      });
      return copy;
    }
    if (typeof cond === 'string') {
      var s = cond.trim();
      if (!s) return {};
      var tm = /^(\d+(?:\.\d+)?)\s*K$/i.exec(s);
      if (tm) return { T: Number(tm[1]) };
      return { note: s };
    }
    return {};
  }

  function normalizeMaterial(mat) {
    if (mat === null || mat === undefined) return '';
    if (typeof mat === 'object') return mat.name != null ? String(mat.name) : formatConditions(mat);
    return String(mat);
  }

  function validateExtraction(raw, knownIds) {
    var warnings = [];
    raw = raw || {};
    var coverage = Array.isArray(raw.coverage) ? raw.coverage.filter(function (id) {
      var ok = knownIds.has(id); if (!ok) warnings.push('coverage names unknown node: ' + id);
      return ok;
    }) : [];
    var value_instances = (Array.isArray(raw.value_instances) ? raw.value_instances : [])
      .filter(function (vi) {
        if (!vi || typeof vi.quote !== 'string' || vi.quote.trim() === '') {
          warnings.push('dropped a value with no quote: ' + JSON.stringify(vi && vi.value));
          return false;
        }
        if (typeof vi.value !== 'number' || !isFinite(vi.value)) {
          warnings.push('dropped a non-numeric value');
          return false;
        }
        return true;
      })
      .map(function (vi) {
        var known = vi.node_id && knownIds.has(vi.node_id);
        return {
          node_id: known ? vi.node_id : null,
          novel: !known,
          material: normalizeMaterial(vi.material),
          conditions: (vi.conditions !== null && vi.conditions !== undefined) ? vi.conditions : '',
          value: vi.value,
          units: vi.units || '',
          uncertainty: (typeof vi.uncertainty === 'number' && isFinite(vi.uncertainty)) ? vi.uncertainty : null,
          quote: vi.quote.trim(),
          page: (typeof vi.page === 'number') ? vi.page : null,
          kind: (vi.kind === 'measurement' || vi.kind === 'simulation') ? vi.kind : undefined
        };
      });
    var novel_quantities = Array.isArray(raw.novel_quantities) ? raw.novel_quantities : [];
    return { coverage: coverage, value_instances: value_instances,
             novel_quantities: novel_quantities, warnings: warnings };
  }

  function toInstances(confirmed) {
    return confirmed.map(function (c) {
      return {
        variable: c.node_id,
        material: normalizeMaterial(c.material),
        conditions: c.conditions || {},
        value: c.value,
        units: c.units || '',
        uncertainty: (typeof c.uncertainty === 'number') ? c.uncertainty : null,
        source: { kind: 'measurement', ref: c.source_ref || '',
                  detail: c.quote ? ('quoted: ' + c.quote) : '' }
      };
    });
  }

  function slugify(s) {
    return String(s || '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');
  }

  function normalizeSourceRef(ref, fallbackTitle) {
    var raw = (ref !== null && ref !== undefined && String(ref).trim())
      ? String(ref).trim() : slugify(fallbackTitle);
    if (!raw) return 'paper:untitled';
    if (SCHEME_RE.test(raw)) return raw;
    return 'paper:' + raw;
  }

  // Build a single contributable instance record matching the committed
  // docs/data/instances/*.json schema exactly:
  // {id, kind, lineage: {node, material, conditions, values, source}, source: {kind, ref, detail}}
  // `vi` is a validated value-instance (node_id, material, conditions, value,
  // units, uncertainty, quote, page); `paper` is {title, ref, kind?}.
  function buildInstance(vi, paper) {
    paper = paper || {};
    var title = paper.title || '';
    var sourceRef = normalizeSourceRef(paper.ref, title);
    var kind = paper.kind === 'measurement' ? 'measurement'
      : (paper.kind === 'simulation' ? 'simulation'
        : (vi && vi.kind === 'measurement' ? 'measurement' : 'simulation'));
    var detail = (vi && vi.quote) ? String(vi.quote) : '';
    if (vi && (vi.page !== null && vi.page !== undefined && vi.page !== '')) {
      detail += ' (p. ' + vi.page + ')';
    }
    if (title) detail += (detail ? ' ' : '') + title;

    var values = { value: vi.value, units: vi.units || '' };
    if (typeof vi.uncertainty === 'number' && isFinite(vi.uncertainty)) {
      values.uncertainty = vi.uncertainty;
    }
    var lineage = {
      node: vi.node_id,
      material: normalizeMaterial(vi.material),
      conditions: normalizeConditions(vi.conditions),
      values: values
    };
    if (sourceRef.indexOf(':') !== -1) lineage.source = sourceRef;

    return {
      id: lineageId(lineage),
      kind: kind,
      lineage: lineage,
      source: {
        kind: kind,
        ref: sourceRef,
        detail: detail
      }
    };
  }

  // Filename slug for a contributable instance: material-variable-source hints,
  // lowercase, matching the docs/data/instances naming convention. Accepts both
  // the committed {lineage, source} record shape and flat projections.
  function instanceSlug(inst) {
    inst = inst || {};
    var lin = inst.lineage || {};
    var rawVar = inst.variable || lin.node || '';
    var variable = String(rawVar).replace(/\[.*$/, '');
    var mat = normalizeMaterial(inst.material !== undefined ? inst.material : lin.material);
    var rawRef = (inst.source && inst.source.ref) || lin.source || '';
    var paperSlug = String(rawRef).replace(/^[a-z][a-z0-9+.-]*:/i, '');
    return slugify([mat, variable, paperSlug].filter(Boolean).join('-'));
  }

  function aggregateCoverage(papers) {
    var touched = new Set();
    var instanceCount = {};
    (papers || []).forEach(function (p) {
      (p.coverage || []).forEach(function (id) { touched.add(id); });
      (p.value_instances || []).forEach(function (vi) {
        if (vi && vi.node_id) {
          touched.add(vi.node_id);
          instanceCount[vi.node_id] = (instanceCount[vi.node_id] || 0) + 1;
        }
      });
    });
    return { touched: touched, instanceCount: instanceCount };
  }

  var api = {
    validateExtraction: validateExtraction,
    toInstances: toInstances,
    aggregateCoverage: aggregateCoverage,
    slugify: slugify,
    formatConditions: formatConditions,
    normalizeConditions: normalizeConditions,
    normalizeSourceRef: normalizeSourceRef,
    lineageId: lineageId,
    buildInstance: buildInstance,
    instanceSlug: instanceSlug
  };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  root.LearnLib = api;
})(typeof globalThis !== 'undefined' ? globalThis : this);
