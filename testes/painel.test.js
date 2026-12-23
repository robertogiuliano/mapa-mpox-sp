// node --test testes/painel.test.js : a função do servidor em São Paulo, com uma prefeitura simulada
const test = require('node:test'), A = require('node:assert'), http = require('http');
const v = n => JSON.stringify({ 1: { vacina: n, disponibilidade: 1, ordem: 1 } });
const chamar = async (corpo, status = 200) => {
  const s = http.createServer((q, r) => { r.statusCode = status; r.end(corpo) }).listen(0); await new Promise(r => s.once('listening', r));
  process.env.API_PREFEITURA = `http://localhost:${s.address().port}/`; delete require.cache[require.resolve('../api/painel.js')];
  const o = { h: {} }; await require('../api/painel.js')({}, { setHeader: (k, x) => o.h[k] = x, status(c) { o.c = c; return this }, json: j => o.j = j }); s.close(); return o;
};
test('devolve só postos com mpox', async () => {
  const o = await chamar(JSON.stringify([{ unidade: 'A', vacinas: v('MPOX'), last_info: 'x', outro: 1 }, { unidade: 'B', vacinas: v('DENGUE') }, { unidade: 'C', vacinas: null }]));
  A.equal(o.c, 200); A.deepEqual(o.j.map(u => u.unidade), ['A']); A.equal(o.h['Access-Control-Allow-Origin'], '*'); A.ok(!('outro' in o.j[0]));
});
test('erro da prefeitura vira 502, fora do cache', async () => {
  for (const [c, s] of [['x', 500], ['[]', 200], ['<html>', 200]]) { const o = await chamar(c, s); A.equal(o.c, 502); A.equal(o.h['Cache-Control'], 'no-store') }
});
