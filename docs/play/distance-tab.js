/* Distance tab controller for the OpenMaterials Playground.
 * Renders distances.json (registry + silicon zoo + committed pairs),
 * compares two committed sources using the shared loadPlayInstances() promise
 * (never double-fetching instances.json), runs the live comp@1 formula toy,
 * and reads/writes selection state for the Share button. */
(function (root) {
  'use strict';

  var distLoaded = false;
  var tryWired = false;
  var papersPromise = null;
  var papersGroups = {};
  var pendingPair = null;

  function getDeps(deps) {
    return deps || root.__PLAY_DISTANCE_DEPS__ || {};
  }

  function renderDistanceRegistry(deps) {
    if (distLoaded) return;
    distLoaded = true;
    var esc = deps.esc;
    fetch('../data/distances.json').then(function (r) { return r.json(); }).then(function (d) {
      var reg = d.registry || { distances: [] };
      var html = '<table class="pg-table stack"><thead><tr><th>Metric</th><th>What it is</th>' +
        '<th>True metric</th><th>Invariances</th></tr></thead><tbody>';
      reg.distances.forEach(function (m) {
        var isDefault = reg.default && reg.default.indexOf(m.id) === 0;
        html += '<tr><td data-label="Metric"><code>' + esc(m.key) + '</code>' + (isDefault ? ' (default)' : '') + '</td>' +
          '<td data-label="What it is">' + esc(m.description) + '</td>' +
          '<td data-label="True metric">' + (m.metric ? 'yes' : 'no') + '</td>' +
          '<td data-label="Invariances">' + esc((m.invariances || []).join(', ')) + '</td></tr>';
      });
      html += '</tbody></table>';
      document.getElementById('distRegistry').innerHTML = html;

      var zoo = d.zoo || { rows: [] };
      document.getElementById('distZooNote').textContent = zoo.note || '';
      var ids = reg.distances.filter(function (m) { return !m.input || m.input === 'structure'; })
        .map(function (m) { return m.id; });
      var zh = '<table class="pg-table stack"><thead><tr><th>Compared with ' + esc(zoo.reference || 'the reference') + '</th>' +
        ids.map(function (id) { return '<th>' + esc(id) + '</th>'; }).join('') + '</tr></thead><tbody>';
      (zoo.rows || []).forEach(function (row) {
        zh += '<tr><td data-label="Compared with ' + esc(zoo.reference || 'the reference') + '">' + esc(row.name) + '</td>' + ids.map(function (id) {
          var v = row.distances ? row.distances[id] : null;
          return '<td data-label="' + esc(id) + '">' + (v == null ? '\u221e' : esc(String(v))) + '</td>';
        }).join('') + '</tr>';
      });
      zh += '</tbody></table>';
      document.getElementById('distZoo').innerHTML = zh;

      var c = d.committed || {};
      document.getElementById('distCommitted').textContent = c.pairs && c.pairs.length
        ? 'Committed configurations, pairwise ' + (c.metric || '') + ': ' +
          c.pairs.map(function (p) { return p.a.name + ' to ' + p.b.name + ' = ' + p.distance; }).join('; ')
        : '';
    }).catch(function (e) {
      document.getElementById('distRegistry').innerHTML =
        '<p class="pg-empty">The distance registry did not load: ' + esc(e.message) + '</p>';
    });
  }

  function renderTryDistance() {
    var out = document.getElementById('distTryComp');
    var word = document.getElementById('distTryWord');
    var fill = document.getElementById('distTryFill');
    var fa = root.omdcJS.parseFormula(document.getElementById('distTryFa').value);
    var fb = root.omdcJS.parseFormula(document.getElementById('distTryFb').value);
    if (!fa || !fb) {
      out.textContent = '';
      fill.style.width = '0';
      word.textContent = 'Not a parseable formula. Use element symbols, such as Si, GaAs, or SiO2.';
      return;
    }
    var d = root.omdcJS.compElmd(fa, fb);
    out.textContent = 'comp@1 = ' + (d === 0 ? '0' : d.toFixed(2));
    fill.style.width = (Math.min(d, 20) / 20 * 100).toFixed(1) + '%';
    word.textContent =
      d === 0 ? 'Same composition: any polymorph of one matches the other.' :
      d <= 1 ? 'Neighbors: one element swapped for an adjacent one on the Pettifor scale.' :
      d < 4 ? 'Same neighborhood of the periodic table.' :
      d < 10 ? 'Different chemical families.' :
      'Unrelated chemistry.';
  }

  function initTryDistance(opts) {
    if (opts && typeof opts.fa === 'string' && opts.fa) {
      document.getElementById('distTryFa').value = opts.fa;
    }
    if (opts && typeof opts.fb === 'string' && opts.fb) {
      document.getElementById('distTryFb').value = opts.fb;
    }
    if (!tryWired) {
      tryWired = true;
      ['distTryFa', 'distTryFb'].forEach(function (id) {
        document.getElementById(id).addEventListener('input', renderTryDistance);
      });
      document.querySelectorAll('.dist-try-pair').forEach(function (a) {
        a.addEventListener('click', function (ev) {
          ev.preventDefault();
          document.getElementById('distTryFa').value = a.getAttribute('data-a');
          document.getElementById('distTryFb').value = a.getAttribute('data-b');
          renderTryDistance();
        });
      });
    }
    renderTryDistance();
  }

  function seriesOf(src, deps) {
    var out = {};
    (papersGroups[src] || []).forEach(function (r) {
      var T = r.conditions ? r.conditions.T : null;
      if (typeof r.value !== 'number') return;
      var key = (r.variable || '?') + ' | ' + (r.material || '?') + ' | ' + (r.units || '');
      var u = root.Sources.unit(r.units || '');
      (out[key] = out[key] || {
        pts: [],
        material: r.material,
        units: u,
        label: deps.nodeName(r.variable) + ', ' + (r.material || '?') + (u ? ' (' + u + ')' : '')
      }).pts.push({ x: typeof T === 'number' ? T : null, y: r.value });
    });
    return out;
  }

  function seriesText(S, deps) {
    return S.pts.map(function (p) {
      return deps.fmtSig(p.y) + (S.units ? ' ' + S.units : '') + (p.x !== null ? ' at ' + p.x + ' K' : '');
    }).join(', ');
  }

  function renderPapersCompare(deps) {
    deps = getDeps(deps);
    var esc = deps.esc;
    var refA = document.getElementById('distPaperA').value;
    var refB = document.getElementById('distPaperB').value;
    var A = seriesOf(refA, deps), B = seriesOf(refB, deps);
    var shared = Object.keys(A).filter(function (k) { return k in B; });
    var html = '';
    if (shared.length) {
      html += '<table class="pg-table stack"><thead><tr><th>Shared quantity</th>' +
        '<th>Source A</th><th>Source B</th><th>curve@1</th></tr></thead><tbody>';
      shared.forEach(function (k) {
        var pa = A[k].pts.filter(function (p) { return p.x !== null; });
        var pb = B[k].pts.filter(function (p) { return p.x !== null; });
        var cell = 'No shared temperature';
        var matches = [];
        pa.forEach(function (pp) { pb.forEach(function (q) { if (pp.x === q.x) matches.push([pp.x, pp.y, q.y]); }); });
        if (matches.length && !(pa.length > 1 && pb.length > 1)) {
          cell = matches.map(function (m) {
            var scale = (Math.abs(m[1]) + Math.abs(m[2])) / 2 || 1;
            return 'at ' + m[0] + ' K: relative difference ' + (Math.abs(m[1] - m[2]) / scale * 100).toFixed(1) + '%';
          }).join('; ');
        }
        if (pa.length > 1 && pb.length > 1) {
          var d = root.omdcJS.curveRel(
            pa.map(function (p) { return p.x; }), pa.map(function (p) { return p.y; }),
            pb.map(function (p) { return p.x; }), pb.map(function (p) { return p.y; })
          );
          cell = d === null ? 'No shared temperature range' : d.toFixed(4);
        }
        html += '<tr><td data-label="Shared quantity">' + esc(A[k].label) + '</td><td data-label="Source A">' + esc(seriesText(A[k], deps)) + '</td>' +
          '<td data-label="Source B">' + esc(seriesText(B[k], deps)) + '</td><td data-label="curve@1">' + esc(cell) + '</td></tr>';
      });
      html += '</tbody></table>';
    } else {
      html += '<p class="pg-note">The two sources share no quantity for the same material and units.</p>';
    }
    var mats = function (S) {
      var seen = {};
      Object.keys(S).forEach(function (k) { var m = S[k].material; if (m) seen[m] = root.omdcJS.parseFormula(m); });
      return seen;
    };
    var ma = mats(A), mb = mats(B);
    var rows = [];
    Object.keys(ma).forEach(function (a) {
      Object.keys(mb).forEach(function (b) {
        if (ma[a] && mb[b]) rows.push([a, b, root.omdcJS.compElmd(ma[a], mb[b]).toFixed(3)]);
        else rows.push([a, b, 'Not a parseable formula']);
      });
    });
    if (rows.length) {
      var cap = 12;
      html += '<table class="pg-table stack" style="margin-top:10px"><thead><tr><th>Material of A</th><th>Material of B</th><th>comp@1</th></tr></thead><tbody>' +
        rows.slice(0, cap).map(function (r) {
          return '<tr><td data-label="Material of A">' + esc(r[0]) + '</td><td data-label="Material of B">' + esc(r[1]) + '</td><td data-label="comp@1">' + esc(r[2]) + '</td></tr>';
        }).join('') +
        '</tbody></table>' + (rows.length > cap ? '<p class="pg-note">Showing ' + cap + ' of ' + rows.length + ' material pairs.</p>' : '');
    }
    document.getElementById('distPapers').innerHTML = html;
  }

  function applySelectedSources(selA, selB, pair) {
    if (!pair) return false;
    var applied = false;
    if (pair.a && papersGroups[pair.a]) { selA.value = pair.a; applied = true; }
    if (pair.b && papersGroups[pair.b]) { selB.value = pair.b; applied = true; }
    return applied;
  }

  function initPapersCompare(deps, opts) {
    var esc = deps.esc;
    if (opts && (opts.a || opts.b)) pendingPair = { a: opts.a || '', b: opts.b || '' };
    if (papersPromise) {
      return papersPromise.then(function () {
        if (pendingPair) {
          var selA = document.getElementById('distPaperA');
          var selB = document.getElementById('distPaperB');
          if (applySelectedSources(selA, selB, pendingPair)) renderPapersCompare(deps);
          pendingPair = null;
        }
      });
    }
    papersPromise = deps.loadPlayInstances().then(function (rows) {
      var filtered = (Array.isArray(rows) ? rows : []).filter(function (r) { return r && r.source && r.source.ref; });
      papersGroups = root.Sources.groups(filtered);
      var refs = Object.keys(papersGroups);
      refs.sort(function (a, b) {
        var pa = a.indexOf('paper:') === 0 ? 0 : 1;
        var pb = b.indexOf('paper:') === 0 ? 0 : 1;
        return pa !== pb ? pa - pb : (a < b ? -1 : 1);
      });
      var codes = deps.getCodes ? deps.getCodes() : {};
      var optHtml = refs.map(function (r) {
        return '<option value="' + esc(r) + '">' + esc(root.Sources.titleOf(papersGroups[r], codes) || r) + '</option>';
      }).join('');
      var selA = document.getElementById('distPaperA');
      var selB = document.getElementById('distPaperB');
      selA.innerHTML = optHtml;
      selB.innerHTML = optHtml;
      if (refs.length > 1) selB.value = refs[1];
      if (!applySelectedSources(selA, selB, pendingPair)) {
        var S = refs.map(function (r) { return seriesOf(r, deps); });
        pick: for (var i = 0; i < refs.length; i++) {
          for (var j = i + 1; j < refs.length; j++) {
            if (Object.keys(S[i]).some(function (k) { return k in S[j]; })) {
              selA.value = refs[i]; selB.value = refs[j]; break pick;
            }
          }
        }
      }
      pendingPair = null;
      selA.addEventListener('change', function () { renderPapersCompare(deps); });
      selB.addEventListener('change', function () { renderPapersCompare(deps); });
      renderPapersCompare(deps);
    }).catch(function (e) {
      document.getElementById('distPapers').innerHTML =
        '<p class="pg-empty">The committed values did not load: ' + esc(e.message) + '</p>';
    });
    return papersPromise;
  }

  function activate(deps, opts) {
    deps = getDeps(deps);
    renderDistanceRegistry(deps);
    initTryDistance(opts);
    return initPapersCompare(deps, opts);
  }

  function getShareParams() {
    var selA = document.getElementById('distPaperA');
    var selB = document.getElementById('distPaperB');
    var inFa = document.getElementById('distTryFa');
    var inFb = document.getElementById('distTryFb');
    return {
      a: selA ? selA.value : '',
      b: selB ? selB.value : '',
      fa: inFa ? inFa.value.trim() : '',
      fb: inFb ? inFb.value.trim() : ''
    };
  }

  root.PlayDistance = {
    activate: activate,
    getShareParams: getShareParams,
    renderTryDistance: renderTryDistance
  };
})(typeof window !== 'undefined' ? window : this);
