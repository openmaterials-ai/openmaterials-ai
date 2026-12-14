"""The tracer, the agreement table and the lineage tour, checked in headless Chrome."""
import json

import pytest

from test_map_page import DOCS, run, serve

KAPPA = "ThermalConductivity[bte_solver=direct_inverse]"


@pytest.fixture(scope="module")
def server():
    with serve() as s:
        yield s


def test_the_tracer_escapes_a_formula_katex_cannot_render(server):
    got = run(server, "../map-trace/", """w.katex.renderToString = () => { throw new Error('x'); };
      return w.eval('tex')('<img src=x onerror=alert(1)>');""")
    assert got == "<code>&lt;img src=x onerror=alert(1)&gt;</code>"


def test_the_tracer_draws_one_arrowhead_per_node_and_direction(server):
    got = run(server, "../map-trace/", """await wait(200);
      const heads = {}, ends = {};
      d.querySelectorAll('.edge.up, .edge.down').forEach(el => {
        const t = el.dataset.edge.split('>>')[1], k = t + ' ' + (el.classList.contains('up') ? 'up' : 'down');
        if (el.getAttribute('marker-end')) heads[k] = (heads[k] || 0) + 1;
        const p = el.getPointAtLength(el.getTotalLength()); (ends[t] = ends[t] || new Set()).add(Math.round(p.x) + ',' + Math.round(p.y));
      });
      return {heads: Object.values(heads), painted: d.querySelectorAll('.edge.up, .edge.down').length, ends: Object.values(ends).map(s => s.size)};""")
    assert got["painted"] > len(got["heads"]) > 0 and set(got["heads"]) == {1} and set(got["ends"]) == {1}


def test_the_tracer_frames_the_trace_left_of_the_drawer(server):
    # a trace that fits shows whole; a larger one centers its quantity; both stay out from under the drawer
    for w_, h_ in ((1440, 900), (1280, 800)):
        got = run(server, "../map-trace/", """await wait(200);
          const box = (el) => el.getBoundingClientRect(), cy = box(d.getElementById('cy')), free = cy.width - 392;
          const seen = () => { const sel = box(d.querySelector('.node.sel rect'));
            const traced = [...d.querySelectorAll('.node.up rect, .node.down rect, .node.sel rect')].map(box);
            return {sel: [sel.left, sel.right, sel.top, sel.bottom], all: traced.every(r => r.left >= 0 && r.right <= free && r.top >= cy.top && r.bottom <= cy.bottom), n: traced.length}; };
          const big = seen();
          w.trace('ThermalConductivity[effective_medium=nan,orientation=aligned]'); await wait(200);
          return {big, small: seen(), free, top: cy.top, bottom: cy.bottom};""", w_, h_)
        s_ = got["big"]["sel"]
        assert 0 <= s_[0] and s_[1] <= got["free"] and abs((s_[0] + s_[1]) / 2 - got["free"] / 2) < 2, (w_, got)
        assert got["small"]["all"] is True and got["small"]["n"] > 1, (w_, got)


@pytest.mark.parametrize("w,h", [(1440, 900), (375, 812)])
def test_a_link_to_a_section_lands_on_it_after_the_groups_render(server, w, h):
    # Fig. 1 links to /agreement/#silicon, which sits below the groups the script draws
    got = run(server, "../agreement/#silicon", """await wait(100);
      return {top: d.getElementById('silicon').getBoundingClientRect().top, y: w.scrollY};""", w, h, ready=".grp")
    assert got["y"] > 0 and abs(got["top"]) < 80, got


def test_agreement_rows_open_their_instance_and_their_quantity(server):
    data = json.loads((DOCS / "data" / "agreement.json").read_text())
    got = run(server, "../agreement/", """return {values: [...d.querySelectorAll('td.val a')].map(a => a.getAttribute('href')),
      methods: [...d.querySelectorAll('td.est a')].map(a => a.getAttribute('href')),
      obs: [...d.querySelectorAll('.grp-head a.obs')].map(a => a.getAttribute('href'))};""", ready=".grp")
    members = [m for g in data["groups"] for m in g["members"]]
    enc = lambda s: s.replace("[", "%5B").replace("]", "%5D").replace("=", "%3D").replace(",", "%2C")
    assert got["values"] == [f"../i/{m['id']}/" for m in members]
    assert got["methods"] == [f"../map/#node={enc(m['node'])}" for m in members]
    assert got["obs"] == [f"../map/#node={enc(g['observable'])}" for g in data["groups"]]


def test_the_lineage_diagram_scrolls_sideways_on_a_phone(server):
    got = run(server, "../lineage/", """const box = d.querySelector('.dagbox'), legend = d.querySelector('.legend');
      const probe = d.createElement('i'); probe.style.color = 'var(--accent)'; d.body.appendChild(probe); const accent = getComputedStyle(probe).color; probe.remove();
      const obs = getComputedStyle(d.querySelector('.n.obs rect'));
      return {shown: box.getBoundingClientRect().height > 0 && legend.getBoundingClientRect().height > 0, scrolls: box.scrollWidth > box.clientWidth,
              page: d.documentElement.scrollWidth <= w.innerWidth, accent: [obs.fill, obs.stroke].includes(accent)};""", 375, 812, ready=".n")
    assert got == {"shown": True, "scrolls": True, "page": True, "accent": False}
