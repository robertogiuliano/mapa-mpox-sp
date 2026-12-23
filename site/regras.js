'use strict';
/* Regras do mapa, sem acesso à página: podem ser testadas isoladamente (testes/regras.test.js). */
const Regras = (() => {
  const H = 36e5, FONTES = ['prefeitura', 'relato', 'observa'];
  const MPOX = /MPOX|MONKEYPOX|VARIOLA (SIMIA|DOS MACACOS)|JYNNEOS|MVA[- ]?BN/;
  const norm = s => String(s ?? '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toUpperCase().replace(/\s+/g, ' ').trim();
  const recente = (iso, agora, horas = 24) => { const t = Date.parse(iso); return t <= agora + 10 * 6e4 && agora - t <= horas * H };

  /** Sinais {tem, em} de um local, das últimas 24 h. `divergente`: a fonte só informa que os relatos divergem. */
  function sinais(status, agora, fonte = '') {
    const s = status || {}, out = [], usa = k => (!fonte || fonte === k) && s[k];
    if (usa('prefeitura') && s.prefeitura.vacina != null) {
      const p = s.prefeitura;
      // A cópia diz só se a atualização do posto tem mais de 2 h (sem horário) ou menos (usa o meio do intervalo).
      if (p.informado_em) out.push({ tem: p.vacina, em: p.informado_em, fonte: 'prefeitura' });
      else if (p.direto) out.push({ tem: p.vacina, em: p.lido_em, fonte: 'prefeitura', vago: true });
      else out.push({ tem: p.vacina, em: new Date(Date.parse(p.lido_em) - (p.atrasada ? 3.1 : 1) * H).toISOString(), fonte: 'prefeitura', vago: true });
    }
    if (usa('relato')) {
      const r = s.relato;
      if (r.sinais?.length) r.sinais.forEach(x => out.push({ ...x, fonte: 'relato' }));
      else if (r.estado === 'nao' && recente(r.lido_em, agora)) out.push({ tem: false, em: r.lido_em, fonte: 'relato', vago: true });
      else if (r.estado === 'misto') out.push({ divergente: true, em: r.lido_em, fonte: 'relato' });
    }
    if (usa('observa')) {
      const o = s.observa;
      if (o.estado === 'misto') out.push({ divergente: true, em: o.lido_em, fonte: 'observa' });
      else if (o.estado !== 'agenda') out.push({ tem: o.estado === 'tinha', em: o.lido_em, fonte: 'observa' });
    }
    return out.filter(x => recente(x.em, agora));
  }

  /** Decide por um conjunto de sinais: o mais recente vale, junto com os que estão a até 90 min dele. */
  function decidir(todos, agora) {
    const claros = todos.filter(x => !x.divergente);
    if (!claros.length) return { e: todos.length ? 'misto' : 'sem' };
    const ultimo = Math.max(...claros.map(x => Date.parse(x.em)));
    const juntos = claros.filter(x => ultimo - Date.parse(x.em) <= 1.5 * H);
    const datados = juntos.filter(x => !x.vago).map(x => Date.parse(x.em)), em = datados.length ? new Date(Math.max(...datados)).toISOString() : undefined;
    const tem = juntos.some(x => x.tem), falta = juntos.some(x => !x.tem);
    if (tem && falta) return { e: 'misto', em };
    if (falta) return { e: 'nao', em };
    return { e: agora - ultimo <= 3 * H ? 'sim' : 'tinha', em };
  }

  /** Situação do local: sim, tinha (mais de 3 h), misto, nao ou sem. `em` só aparece quando a fonte informa o horário.
   *  A prefeitura decide. Relatos mais novos que ela confirmam ou, se dizem o contrário, marcam "misto".
   *  Local ausente do painel fica com os relatos, e `relatos: true` avisa isso. */
  function situacao(status, agora, fonte = '') {
    const todos = sinais(status, agora, fonte), oficial = todos.find(x => x.fonte === 'prefeitura');
    if (fonte || !oficial) return { ...decidir(todos, agora), ...(todos.length && fonte !== 'prefeitura' ? { relatos: true } : {}) };
    const o = decidir([oficial], agora), r = decidir(todos.filter(x => x !== oficial && Date.parse(x.em) > Date.parse(oficial.em)), agora);
    if (r.e === 'misto' || r.e === 'sem') return o;
    return (r.e === 'nao') === (o.e === 'nao') ? r : { e: 'misto', em: r.em };
  }

  const temInfo = (status, agora, fonte) => FONTES.some(k => (!fonte || fonte === k) && status?.[k] && (sinais(status, agora, k).length || recente(status[k].lido_em, agora)));

  function acharLocal(nome, locais) {
    const n = norm(nome) + ' ';
    const outro = locais.find(l => l.outros_nomes?.some(o => n.includes(norm(o))));
    if (outro) return outro;
    const tipo = /\bSAE\b/.test(n) ? 'sae' : /\b(CRIE|HOSPITAL|INSTITUTO|UNIFESP)\b/.test(n) ? 'crie' : /\bCRT\b/.test(n) ? 'crt' : null;
    return tipo && locais.find(l => l.id.startsWith(tipo) && l.chaves.some(c => n.includes(norm(c)))) || null;
  }

  function lerHora(t) {
    t = String(t ?? '').trim();
    let m = t.match(/^(\d{4})-(\d\d)-(\d\d)[T ](\d\d):(\d\d)/);
    if (m) return `${m[1]}-${m[2]}-${m[3]}T${m[4]}:${m[5]}:00-03:00`;
    m = t.match(/^(\d\d)\/(\d\d)\/(\d{4})\D+(\d\d):(\d\d)/);
    return m ? `${m[3]}-${m[2]}-${m[1]}T${m[4]}:${m[5]}:00-03:00` : null;
  }

  /** Lê /api/dados do De Olho na Fila. vacinas: 0 indisponível, 1 disponível, 2 não ofertada. */
  function lerPainel(dados, locais, agoraISO) {
    if (!Array.isArray(dados)) throw new Error('formato inesperado');
    const unidades = {}, extras = [];
    for (const u of dados) {
      let v = u.vacinas || {};
      if (typeof v === 'string') try { v = JSON.parse(v) } catch { continue }
      const d = Object.values(v || {}).filter(x => MPOX.test(norm(x?.vacina))).map(x => x.disponibilidade).filter(x => x === 0 || x === 1);
      if (!d.length) continue;
      const st = { vacina: d.includes(1), lido_em: agoraISO, direto: true }, h = lerHora(u.last_info);
      if (h) st.informado_em = h;
      if (u.indice_fila) st.fila = String(u.indice_fila).toLowerCase().replace(/^fila\s+/, '');
      const l = acharLocal(u.unidade, locais);
      if (l) unidades[l.id] = st;
      else if (st.vacina) extras.push({ id: 'extra-' + norm(u.unidade).toLowerCase().replace(/[^a-z0-9]+/g, '-'), nome: String(u.unidade), endereco: String(u.endereco || u.unidade), bairro: String(u.distrito || ''), regiao: String(u.coordenadoria || ''), status: { prefeitura: st } });
    }
    return { unidades, extras };
  }
  return { FONTES, norm, recente, sinais, situacao, temInfo, acharLocal, lerHora, lerPainel };
})();
if (typeof module !== 'undefined') module.exports = Regras;
