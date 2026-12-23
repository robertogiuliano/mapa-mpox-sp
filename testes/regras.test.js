// node --test testes/regras.test.js
const test = require('node:test'), A = require('node:assert'), fs = require('fs'), path = require('path');
const R = require('../site/regras.js'), locais = JSON.parse(fs.readFileSync(path.join(__dirname, '../site/dados/locais.json')));
const T = Date.parse('2026-12-23T10:40:00-03:00'), h = x => new Date(T - x * 36e5).toISOString();
const rel = (...x) => ({ relato: { estado: 'misto', lido_em: h(0), sinais: x.map(([tem, a]) => ({ tem, em: h(a) })) } });
test('vale a informação mais recente', () => {
  A.equal(R.situacao(rel([true, 3], [false, .5]), T).e, 'nao'); A.equal(R.situacao(rel([false, 4], [true, .5]), T).e, 'sim');
  A.equal(R.situacao(rel([false, 1], [true, .5]), T).e, 'misto'); A.equal(R.situacao(rel([true, 5]), T).e, 'tinha'); A.equal(R.situacao(rel([true, 25]), T).e, 'sem');
});
const pre = (tem, a) => ({ prefeitura: { vacina: tem, lido_em: h(0), informado_em: h(a) } });
test('a prefeitura decide e os relatos apoiam', () => {
  const s = (p, r) => R.situacao({ ...p, ...r }, T);
  A.deepEqual(s(pre(true, 1), rel([false, 2])), { e: 'sim', em: h(1) });            // relato mais antigo que o painel
  A.deepEqual(s(pre(true, 4), rel([true, .5])), { e: 'sim', em: h(.5) });           // relato novo confirma
  A.deepEqual(s(pre(true, 4), rel([false, .5])), { e: 'misto', em: h(.5) });        // relato novo contradiz
  A.deepEqual(s(pre(false, 4), rel([true, .5])), { e: 'misto', em: h(.5) });
  A.deepEqual(s(pre(false, 4), rel([true, .5], [false, .6])), { e: 'nao', em: h(4) }); // relatos divididos: fica a prefeitura
  A.deepEqual(s({}, rel([true, 1])), { e: 'sim', em: h(1), relatos: true });        // fora do painel
});
test('painel atrasado sozinho vira "tinha", sem horário inventado', () => {
  const s = { prefeitura: { vacina: true, atrasada: true, lido_em: h(0) } }; A.deepEqual(R.situacao(s, T), { e: 'tinha', em: undefined });
});
test('filtro por fonte isola a fonte', () => {
  const s = { prefeitura: { vacina: true, lido_em: h(0) }, observa: { estado: 'nao', lido_em: h(.2) } };
  A.equal(R.situacao(s, T).e, 'misto'); A.equal(R.situacao(s, T, 'prefeitura').e, 'sim'); A.equal(R.situacao(s, T, 'observa').e, 'nao'); A.equal(R.situacao(s, T, 'relato').e, 'sem');
});
test('painel: 0, 1, 2, texto inválido e horários', () => {
  const u = (n, d, l) => ({ unidade: n, last_info: l, indice_fila: 'FILA GRANDE', vacinas: JSON.stringify({ a: { vacina: 'Mpox', disponibilidade: d }, b: { vacina: 'Dengue', disponibilidade: 1 } }) });
  const p = R.lerPainel([u('SAE IST/AIDS PENHA', 1, '23/12/2026 10:20:11'), u('SAE IST/AIDS LAPA', 0, '2026-12-23 09:00:00'), u('SAE IST/AIDS BUTANTÃ', 2), u('UBS X', 1), { unidade: 'UBS Z', vacinas: '{ruim' }, { unidade: 'UBS W', vacinas: null }], locais, h(0));
  A.deepEqual(Object.keys(p.unidades).sort(), ['sae-lapa', 'sae-penha']); A.equal(p.unidades['sae-penha'].informado_em, '2026-12-23T10:20:00-03:00'); A.equal(p.extras.length, 1);
  A.throws(() => R.lerPainel({ erro: 1 }, locais, h(0)));
});
test('5.000 casos aleatórios respeitam as regras', () => {
  let s = Number(process.env.SEMENTE || Date.now() % 1e9); console.log('semente', s);
  const r = () => (s = (s * 1103515245 + 12345) % 2147483648) / 2147483648, b = () => r() < .5;
  for (let i = 0; i < 5000; i++) {
    const st = {};
    if (b()) st.prefeitura = { vacina: b(), atrasada: b(), lido_em: h(r() * 30), ...(b() ? { informado_em: h(r() * 30) } : {}) };
    if (b()) st.relato = { estado: ['tinha', 'nao', 'misto', 'antigo'][r() * 4 | 0], lido_em: h(r() * 3), sinais: Array.from({ length: r() * 5 | 0 }, () => ({ tem: b(), em: h(r() * 30) })) };
    if (b()) st.observa = { estado: ['tinha', 'nao', 'misto', 'agenda'][r() * 4 | 0], lido_em: h(r() * 50) };
    const x = R.situacao(st, T), v = R.sinais(st, T), c = v.filter(y => !y.divergente), of = c.find(y => y.fonte === 'prefeitura'), ctx = JSON.stringify([st, x]);
    A.ok(['sim', 'tinha', 'misto', 'nao', 'sem'].includes(x.e));
    if (x.e === 'sim' || x.e === 'tinha') A.ok(of ? of.tem : c.some(y => y.tem), ctx);  // verde nunca contraria a prefeitura
    if (x.e === 'nao') A.ok(of ? !of.tem : c.some(y => !y.tem), ctx);
    if (c.length && c.every(y => !y.tem)) A.equal(x.e, 'nao', ctx);
    A.equal(!!x.relatos, !of && v.length > 0, ctx);
    if (!v.length) A.equal(x.e, 'sem', ctx);
    if (x.em) A.ok(v.some(y => !y.vago && Date.parse(y.em) === Date.parse(x.em)), ctx); // todo horário mostrado existe na fonte
    A.ok(v.every(y => T - Date.parse(y.em) <= 24 * 36e5 + 1), ctx);
  }
});
test('nome usado pelo painel para o SAE Penha', () => A.equal(R.acharLocal('HOSPITAL DIA PENHA HATIRO SHIMOMOTO', require('../site/dados/locais.json'))?.id, 'sae-penha'));
