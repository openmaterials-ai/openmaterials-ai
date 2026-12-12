const test = require('node:test');
const assert = require('node:assert');
const L = require('./lib.js');

test('validateExtraction drops a value-instance with no quote', () => {
  const raw = { coverage: ['Temperature'],
    value_instances: [
      { node_id: 'ThermalConductivity[transport_model=wigner]', material: 'Si',
        conditions: '300K', value: 166, units: 'W/m/K', quote: 'kappa = 166 W/m/K', page: 4 },
      { node_id: 'Temperature', material: 'Si', conditions: '', value: 300, units: 'K',
        quote: '', page: 1 }
    ], formulas: [], novel_quantities: [] };
  const known = new Set(['Temperature', 'ThermalConductivity[transport_model=wigner]']);
  const v = L.validateExtraction(raw, known);
  assert.strictEqual(v.value_instances.length, 1);
  assert.strictEqual(v.value_instances[0].value, 166);
  assert.deepStrictEqual(v.warnings.length >= 1, true);
});

test('validateExtraction marks an unknown node_id as novel', () => {
  const raw = { coverage: [], value_instances: [
    { node_id: 'NotARealNode', material: 'Si', conditions: '', value: 1, units: 'x',
      quote: 'x = 1', page: 1 }], formulas: [], novel_quantities: [] };
  const v = L.validateExtraction(raw, new Set(['Temperature']));
  assert.strictEqual(v.value_instances[0].node_id, null);
  assert.strictEqual(v.value_instances[0].novel, true);
});

test('validateExtraction preserves dict conditions and kind', () => {
  const raw = { coverage: ['Temperature'], value_instances: [
    { node_id: 'Temperature', material: { name: 'Si' }, conditions: { T: 300, T_unit: 'K' },
      value: 300, units: 'K', quote: 'at 300 K', page: 2, kind: 'measurement' }
  ] };
  const v = L.validateExtraction(raw, new Set(['Temperature']));
  assert.strictEqual(v.value_instances[0].material, 'Si');
  assert.deepStrictEqual(v.value_instances[0].conditions, { T: 300, T_unit: 'K' });
  assert.strictEqual(v.value_instances[0].kind, 'measurement');
});

test('formatConditions renders dict conditions cleanly and never emits [object Object]', () => {
  assert.strictEqual(L.formatConditions({ T: 300, T_unit: 'K' }), 'T = 300 K');
  assert.strictEqual(L.formatConditions({ T: 300, P: 1.5, P_unit: 'GPa' }), 'T = 300 K · P = 1.5 GPa');
  assert.strictEqual(L.formatConditions({ T: { value: 300, unit: 'K' } }), 'T = 300 K');
  assert.strictEqual(L.formatConditions('277 K'), '277 K');
  assert.strictEqual(L.formatConditions(''), '');
  assert.strictEqual(L.formatConditions(null), '');
  assert.ok(!L.formatConditions({ a: { b: 1 } }).includes('[object Object]'));
});

test('toInstances emits the commons instance JSON shape', () => {
  const confirmed = [{ node_id: 'ThermalConductivity[transport_model=wigner]', material: 'Si',
    conditions: '300K', value: 166, units: 'W/m/K', uncertainty: null,
    quote: 'kappa = 166 W/m/K', page: 4, source_ref: 'esfarjani-2011' }];
  const recs = L.toInstances(confirmed);
  assert.strictEqual(recs.length, 1);
  const r = recs[0];
  assert.deepStrictEqual(Object.keys(r).sort(),
    ['conditions','material','source','units','uncertainty','value','variable'].sort());
  assert.strictEqual(r.variable, 'ThermalConductivity[transport_model=wigner]');
  assert.strictEqual(r.source.kind, 'measurement');
  assert.strictEqual(r.source.ref, 'esfarjani-2011');
});

test('aggregateCoverage unions touched nodes and counts instances per node', () => {
  const papers = [
    { coverage: ['A','B'], value_instances: [{node_id:'A'},{node_id:'A'}] },
    { coverage: ['B','C'], value_instances: [{node_id:'C'}] }
  ];
  const agg = L.aggregateCoverage(papers);
  assert.deepStrictEqual([...agg.touched].sort(), ['A','B','C']);
  assert.strictEqual(agg.instanceCount['A'], 2);
  assert.strictEqual(agg.instanceCount['C'], 1);
});

test('buildInstance emits the committed docs/data/instances record schema', () => {
  const vi = { node_id: 'ThermalConductivity[transport_model=wigner]', material: 'Si',
    conditions: '277 K', value: 166, units: 'W/m/K', uncertainty: null,
    quote: 'Considering the extrapolated value to be 166 W/mK', page: 8, kind: 'measurement' };
  const inst = L.buildInstance(vi, { title: 'Heat transport in silicon', ref: 'esfarjani-2011' });
  assert.deepStrictEqual(Object.keys(inst).sort(),
    ['id', 'kind', 'lineage', 'source']);
  assert.match(inst.id, /^[0-9a-f]{64}$/);
  assert.strictEqual(inst.kind, 'measurement');
  assert.deepStrictEqual(Object.keys(inst.lineage).sort(),
    ['conditions', 'material', 'node', 'source', 'values']);
  assert.strictEqual(inst.lineage.node, 'ThermalConductivity[transport_model=wigner]');
  assert.strictEqual(inst.lineage.material, 'Si');
  assert.deepStrictEqual(inst.lineage.conditions, { T: 277 });
  assert.deepStrictEqual(inst.lineage.values, { value: 166, units: 'W/m/K' });
  assert.strictEqual(inst.lineage.source, 'paper:esfarjani-2011');
  assert.deepStrictEqual(Object.keys(inst.source).sort(), ['detail', 'kind', 'ref']);
  assert.strictEqual(inst.source.kind, 'measurement');
  assert.strictEqual(inst.source.ref, 'paper:esfarjani-2011');
  assert.ok(inst.source.detail.indexOf('(p. 8)') !== -1);
  assert.ok(inst.source.detail.indexOf('Heat transport in silicon') !== -1);
});

test('buildInstance prevents paper:paper: double-prefixing and preserves existing schemes', () => {
  const vi = { node_id: 'Temperature', material: 'Si', conditions: { T: 300 },
    value: 300, units: 'K', uncertainty: 0.5, quote: 'T = 300 K', page: 1 };
  const withPaper = L.buildInstance(vi, { title: 'Si', ref: 'paper:esfarjani-2011' });
  assert.strictEqual(withPaper.source.ref, 'paper:esfarjani-2011');
  assert.strictEqual(withPaper.lineage.source, 'paper:esfarjani-2011');
  assert.strictEqual(withPaper.lineage.values.uncertainty, 0.5);

  const withDoi = L.buildInstance(vi, { title: 'Si', ref: 'doi:10.1103/PhysRevB.84.085204' });
  assert.strictEqual(withDoi.source.ref, 'doi:10.1103/PhysRevB.84.085204');
  assert.strictEqual(withDoi.lineage.source, 'doi:10.1103/PhysRevB.84.085204');
});

test('buildInstance defaults source.kind to simulation when unspecified', () => {
  const vi = { node_id: 'Temperature', material: 'Si', conditions: '', value: 300,
    units: 'K', uncertainty: null, quote: 'T = 300 K', page: 1 };
  const inst = L.buildInstance(vi, { title: 'Some paper', ref: 'some-paper' });
  assert.strictEqual(inst.kind, 'simulation');
  assert.strictEqual(inst.source.kind, 'simulation');
  assert.deepStrictEqual(inst.lineage.conditions, {});
});

test('instanceSlug works on both committed lineage records and flat projections', () => {
  const vi = { node_id: 'ThermalConductivity[transport_model=wigner]', material: 'Si',
    conditions: '277 K', value: 166, units: 'W/m/K', uncertainty: null,
    quote: '166 W/mK', page: 8 };
  const rec = L.buildInstance(vi, { title: 'Heat transport in silicon', ref: 'paper:esfarjani-2011' });
  assert.strictEqual(L.instanceSlug(rec), 'si-thermalconductivity-esfarjani-2011');

  const flat = { variable: 'ThermalConductivity[transport_model=wigner]', material: 'Si',
    source: { ref: 'paper:esfarjani-2011' } };
  const slug = L.instanceSlug(flat);
  assert.strictEqual(slug, 'si-thermalconductivity-esfarjani-2011');
  assert.match(slug, /^[a-z0-9]+(-[a-z0-9]+)*$/);
});

test('lineageId agrees with committed docs/data/instances records', () => {
  const fs = require('node:fs');
  const path = require('node:path');
  const dir = path.join(__dirname, '..', 'data', 'instances');
  const sample = JSON.parse(fs.readFileSync(
    path.join(dir, 'lgps-activationenergy-atomisticskills-mat-diffusion-analysis-lgps.json'), 'utf8'));
  assert.strictEqual(L.lineageId(sample.lineage), sample.id);
});

test('demo fixture passes validateExtraction against the catalog', () => {
  const fs = require('node:fs');
  const fixture = JSON.parse(fs.readFileSync(__dirname + '/demo/esfarjani-si.json', 'utf8'));
  const catalog = JSON.parse(fs.readFileSync(__dirname + '/../data/catalog.json', 'utf8'));
  const known = new Set(catalog.map(function (c) { return c.id; }));
  const v = L.validateExtraction(fixture.extraction, known);
  assert.strictEqual(v.value_instances.length, 1);
  assert.strictEqual(v.value_instances[0].node_id, 'ThermalConductivity[transport_model=wigner]');
  assert.strictEqual(typeof v.value_instances[0].value, 'number');
});
