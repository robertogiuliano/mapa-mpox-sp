'use strict';
(() => {
const API = 'https://deolhonafila-api.smsprefeiturasp.com.br/api/dados', PAUSA = 60e3, CICLO = 5 * 60e3;
const $ = i => document.getElementById(i), esc = s => String(s ?? '').replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';');
const fmt = (t, o) => new Date(t).toLocaleString('pt-BR', { timeZone: 'America/Sao_Paulo', ...o });
const hora = t => fmt(t, { hour: '2-digit', minute: '2-digit' });
const quando = t => { const d = { day: '2-digit', month: '2-digit' }; return (fmt(t, d) === fmt(Date.now(), d) ? 'hoje' : fmt(t, d)) + ' às ' + hora(t) };
const NOME = { prefeitura: 'De Olho na Fila', relato: 'Tem vacina aí?', observa: 'Observa Mpox' };
const SIT = {
  sim: ['✓', 'Há indicação de vacina', 'com'], tinha: ['✓', 'Tinha vacina na última informação', 'com'], misto: ['!', 'Informações divergem', 'misto'],
  nao: ['×', 'Sem vacina na última informação', 'nao'], sem: ['?', 'Consulte a disponibilidade', 'sem'] };
const SIT_REL = { sim: 'Relatos indicam vacina', tinha: 'Relatos indicavam vacina', misto: 'Relatos divergem', nao: 'Relatos indicam falta', sem: SIT.sem[1] };
const frase = s => s.relatos ? SIT_REL[s.e] : SIT[s.e][1];
let locais = [], U = [], D = [], conf = {}, painel = null, filtro = '', sel = '', map, pins = {}, ultimoPedido = 0, ocupado = false;

const sit = u => Regras.situacao(u.s, Date.now(), $('fonte').value);
const km = (a, b) => { const r = Math.PI / 180, x = (b.lon - a.lon) * r * Math.cos((a.lat + b.lat) / 2 * r), y = (b.lat - a.lat) * r; return 6371 * Math.hypot(x, y) };

function detalhe(u) {
  const f = $('fonte').value, s = u.s || {}, agora = Date.now(), o = [], ok = k => (!f || f === k) && s[k] && Regras.temInfo(s, agora, k);
  if (ok('prefeitura')) {
    const p = s.prefeitura, h = p.informado_em ? `informado pelo posto ${quando(p.informado_em)}` : p.atrasada ? 'última atualização do posto há mais de 2 horas' : `visto ${quando(p.lido_em)}`;
    o.push(`<dt>De Olho na Fila (prefeitura)${p.via ? ', pela cópia de ' + esc(p.via) : ''}</dt><dd>${p.vacina ? 'Vacina disponível' : 'Vacina indisponível'}, ${h}.${p.fila ? ' Fila: ' + esc(p.fila) + ' (para todas as vacinas).' : ''}</dd>`);
  }
  if (ok('relato')) {
    const r = s.relato, l = [r.titulo, ...(r.linhas || []), ...(r.notas || []).map(x => x.replace(/\.$/, ''))].filter(Boolean);
    o.push(`<dt>Tem vacina aí? (relatos)</dt><dd>${(r.estado === 'tinha' ? 'Tinha vacina. ' : '') + l.map(esc).join('. ')}</dd>`);
  }
  if (ok('observa')) {
    const t = { tinha: 'Há relato de dose', misto: 'Relatos divergentes', nao: 'Relato de falta', agenda: 'Relato de lista ou agendamento' }[s.observa.estado] || '';
    o.push(`<dt>Observa Mpox (relatos)</dt><dd>${t}. Mais recente: por volta de ${quando(s.observa.lido_em)}. <a href="https://observampox.netlify.app/">Ler no Observa Mpox</a></dd>`);
  }
  return o.length ? `<dl>${o.join('')}</dl>` : '';
}

const icone = (u, e) => { const t = e === 'sim' ? 32 : e === 'tinha' || e === 'misto' ? 27 : 24; return L.divIcon({ className: 'pin ' + e + (sel === u.id ? ' on' : ''), html: SIT[e][0], iconSize: [t, t] }) };

function desenhar() {
  const ref = D[$('distrito').value], reg = $('regiao').value, fonte = $('fonte').value, agora = Date.now();
  let v = U.filter(u => (!reg || Regras.norm(u.regiao) === Regras.norm(reg)) && (!fonte || Regras.temInfo(u.s, agora, fonte)));
  const S = new Map(v.map(u => [u, sit(u)])), g = u => SIT[S.get(u).e][2], n = k => v.filter(u => g(u) === k).length;
  $('chips').innerHTML = [['', 'Todos', v.length], ['com', 'Com indicação', n('com'), 'sim'], ['misto', 'Divergem', n('misto'), 'misto'], ['nao', 'Sem vacina', n('nao'), 'nao'], ['sem', 'A consultar', n('sem'), 'sem']]
    .map(([k, t, q, c]) => `<button type="button" data-f="${k}" aria-pressed="${filtro === k}">${c ? `<span class="p ${c}" aria-hidden="true">${SIT[c][0]}</span>` : ''}${t} ${q}</button>`).join('');
  v = v.filter(u => !filtro || g(u) === filtro);
  const ord = { sim: 0, tinha: 1, misto: 2, sem: 3, nao: 4 };
  v.forEach(u => u.d = ref && u.lat ? km(ref, u) : null);
  v.sort((a, b) => ref ? (a.d ?? 1e9) - (b.d ?? 1e9) : ord[S.get(a).e] - ord[S.get(b).e] || Date.parse(S.get(b).em || 0) - Date.parse(S.get(a).em || 0) || a.nome.localeCompare(b.nome));
  $('conta').textContent = v.length + (v.length === 1 ? ' local' : ' locais') + (fonte ? ' com informação das últimas 24 horas nesta fonte' : '') + (ref ? ', do mais perto ao mais longe em linha reta' : '');
  $('lista').innerHTML = v.map(u => {
    const st = S.get(u), { e, em } = st, fim = u.endereco.replace(/ \(.*/, '');
    return `<li class="u ${sel === u.id ? 'on' : ''}" id="u-${esc(u.id)}"><h3>${esc(u.nome)}</h3>
<p class="st ${e}-t"><span class="p ${e}" aria-hidden="true">${SIT[e][0]}</span>${frase(st)}</p>${em ? `<p class="quando">Informação mais recente: ${quando(em)}</p>` : e !== 'sem' ? '<p class="quando">Horário exato: a fonte deixa em aberto</p>' : ''}
${detalhe(u)}<p>${esc(u.endereco)}${u.bairro ? ', ' + esc(u.bairro) : ''}${u.d != null ? ` · ${u.d.toFixed(1).replace('.', ',')} km` : ''}</p>${st.relatos && !u.s?.prefeitura ? '<small>Este serviço está fora do painel da prefeitura. A confirmação oficial é por telefone.</small>' : ''}${u.nota ? `<small>${esc(u.nota)}</small>` : ''}${u.aproximado ? '<small>Ponto aproximado no mapa. Siga pelo endereço.</small>' : ''}${u.extra ? '<small>Unidade listada pelo painel da prefeitura, fora da lista oficial de novembro. Confirme por telefone.</small>' : ''}
<div class="ac">${u.telefone ? `<a href="tel:+55${u.telefone.replace(/\D/g, '')}" aria-label="Ligar para ${esc(u.nome)}, ${esc(u.telefone)}">${esc(u.telefone)}</a>` : ''}<a href="https://www.google.com/maps/dir/?api=1&amp;destination=${encodeURIComponent(fim + ', São Paulo, SP')}" aria-label="Como chegar a ${esc(u.nome)}">Como chegar</a>${u.lat ? `<button type="button" data-v="${esc(u.id)}" aria-label="Ver ${esc(u.nome)} no mapa">Ver no mapa</button>` : ''}</div></li>`;
  }).join('') || '<li class="u">Escolha outro filtro para ver mais locais.</li>';
  if (map) for (const u of U) { const m = pins[u.id]; if (!m) continue;
    if (!v.includes(u)) { m.remove(); continue }
    const e = S.get(u).e; m.options.title = m.options.alt = `${u.nome}: ${frase(S.get(u))}`;
    m.setIcon(icone(u, e)).addTo(map).setZIndexOffset(sel === u.id ? 999 : { com: 500, misto: 200 }[SIT[e][2]] || 0);
    const el = m.getElement(); if (el) { el.setAttribute('aria-label', m.options.title); el.title = m.options.title } }
}

function montar() {
  // A leitura direta do painel, feita neste aparelho, substitui a cópia.
  U = locais.map(l => { const s = { ...conf.unidades?.[l.id] };
    if (painel) painel.unidades[l.id] ? s.prefeitura = painel.unidades[l.id] : delete s.prefeitura;
    return { ...l, s } }).concat((painel ? painel.extras : conf.extras || []).map(x => ({ ...x, s: x.status, extra: true })));
  const agora = Date.now(), t = Date.parse(conf.coletado_em), h = +fmt(agora, { hour: '2-digit', hour12: false }), velho = agora - t > 100 * 6e4 && h >= 8 && h < 20;
  $('aviso').textContent = conf.coletado_em ? `Relatos coletados ${quando(t)}.` + (painel ? ` Painel da prefeitura consultado às ${hora(painel.em)}, direto da prefeitura.` : '') + (velho ? ' A coleta automática está atrasada.' : '') : 'Os relatos estão indisponíveis agora. Ligue 156.';
  $('aviso').classList.toggle('velho', velho);
  $('fontes').innerHTML = Regras.FONTES.map(k => { const f = conf.fontes?.[k], dir = k === 'prefeitura' && painel;
    return `<li><b>${NOME[k]}:</b> ${dir ? `consulta direta às ${hora(painel.em)}` : f?.lido_em ? `${f.ok ? 'lida' : 'fora do ar, última leitura'} ${quando(f.lido_em)}` + (k === 'prefeitura' ? f.direto ? ', direto da prefeitura' : ', por cópia' : '') : 'sem leitura recente'}.</li>` }).join('');
  desenhar();
}

const pedir = async (u, ms) => { const c = new AbortController(), t = setTimeout(() => c.abort(), ms);
  try { const r = await fetch(u, { signal: c.signal, cache: 'no-store', credentials: 'omit' }); if (!r.ok) throw new Error('HTTP ' + r.status); return await r.json() } finally { clearTimeout(t) } };

async function atualizar(manual) {
  if (ocupado) return;
  const espera = Math.ceil((ultimoPedido + PAUSA - Date.now()) / 1000);
  if (manual && espera > 0) { $('resultado').textContent = `Acabei de consultar. Tente de novo em ${espera} segundos.`; return }
  ocupado = true; ultimoPedido = Date.now(); $('atualizar').setAttribute('aria-disabled', 'true'); $('atualizar').textContent = 'Atualizando…';
  if (manual) $('resultado').textContent = 'Consultando as fontes…';
  const antes = conf.coletado_em;
  const relatos = pedir('dados/status.json?t=' + Date.now(), 15e3).then(x => { conf = x; montar(); return true }, () => false);
  // Primeiro a prefeitura; se ela só atende a própria página, o servidor do projeto em São Paulo (se configurado).
  const direto = pedir(API, 15e3).catch(async e => { console.info('Painel direto:', e.name, e.message); await relatos; if (!conf.painel_url) throw e; return pedir(conf.painel_url, 15e3) }).then(x => { painel = { ...Regras.lerPainel(x, locais, new Date().toISOString()), em: Date.now() }; return true }, e => { if (painel && Date.now() - painel.em > 30 * 6e4) painel = null; return false });
  const [r, p] = await Promise.all([relatos, direto]);
  montar(); ocupado = false; $('atualizar').removeAttribute('aria-disabled'); $('atualizar').textContent = 'Atualizar agora';
  if (manual) $('resultado').textContent = (p ? 'Painel da prefeitura: consultado agora. ' : 'Painel da prefeitura: sem resposta direta, usando a cópia. ') + (!r ? 'Relatos: tente de novo em instantes.' : conf.coletado_em !== antes ? 'Relatos: há leitura nova.' : `Relatos: a leitura das ${hora(conf.coletado_em)} é a mais recente.`);
}

function abrir(id) {
  sel = id; desenhar(); const m = pins[id]; if (!m) return;
  map.setView(m.getLatLng(), Math.max(map.getZoom(), 14), { animate: false }); m.openPopup();
  if (innerWidth <= 860) $('map').scrollIntoView();
}

async function iniciar() {
  const j = f => fetch('dados/' + f).then(r => r.json());
  let ds; try { [locais, ds] = await Promise.all([j('locais.json'), j('distritos.json')]) } catch { $('aviso').textContent = 'Os dados estão indisponíveis agora. Consulte o De Olho na Fila ou ligue 156.'; return }
  D = ds.map(d => { let a = 0, x = 0, y = 0; const p = d.r.reduce((m, r) => r.length > m.length ? r : m); for (let i = 0; i < p.length - 1; i++) { const c = p[i][0] * p[i + 1][1] - p[i + 1][0] * p[i][1]; a += c; x += (p[i][0] + p[i + 1][0]) * c; y += (p[i][1] + p[i + 1][1]) * c } return { n: d.n, lon: x / (3 * a), lat: y / (3 * a) } });
  D.map((d, i) => [d.n, i]).sort((a, b) => a[0].localeCompare(b[0], 'pt-BR')).forEach(([n, i]) => $('distrito').add(new Option(n, i)));
  if (window.L) {
    map = L.map('map', { scrollWheelZoom: innerWidth > 860, zoomSnap: .25, zoomControl: false }); map.attributionControl.setPrefix('Leaflet');
    L.control.zoom({ zoomInTitle: 'Aproximar', zoomOutTitle: 'Afastar' }).addTo(map);
    const dist = L.geoJSON({ type: 'FeatureCollection', features: ds.map(d => ({ type: 'Feature', properties: { n: d.n }, geometry: { type: 'MultiPolygon', coordinates: d.r.map(r => [r]) } })) }, { interactive: false, style: { color: 'var(--bg)', weight: 1.5, fillColor: 'var(--line)', fillOpacity: 1 } }).addTo(map);
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 19, referrerPolicy: 'strict-origin-when-cross-origin', attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>' })
      .once('tileload', () => dist.setStyle({ fillOpacity: 0, color: '#c4161c', weight: .6 })).addTo(map);
    for (const u of locais) pins[u.id] = L.marker([u.lat, u.lon], { icon: icone(u, 'sem'), title: u.nome, alt: u.nome }).bindPopup(`<b>${esc(u.nome)}</b><br>${esc(u.endereco)}<br>${esc(u.telefone)}`)
      .on('click', () => { sel = u.id; desenhar(); if (innerWidth > 860) $('u-' + u.id)?.scrollIntoView({ block: 'center' }) });
    map.fitBounds(locais.map(u => [u.lat, u.lon]), { padding: [36, 36] });
  }
  montar(); await atualizar(false);
  setInterval(() => { if (!document.hidden && Date.now() - ultimoPedido >= CICLO) atualizar(false) }, 30e3);
  document.addEventListener('visibilitychange', () => { if (!document.hidden && Date.now() - ultimoPedido >= CICLO) atualizar(false) });
}
$('atualizar').onclick = () => atualizar(true);
$('distrito').onchange = () => { const r = D[$('distrito').value]; desenhar(); if (r && map) map.setView([r.lat, r.lon], 12.5, { animate: false }) };
$('regiao').onchange = $('fonte').onchange = desenhar;
$('chips').onclick = e => { const b = e.target.closest('button'); if (b) { filtro = b.dataset.f; desenhar(); $('chips').querySelector(`[data-f="${filtro}"]`).focus() } };
$('lista').onclick = e => { const b = e.target.closest('[data-v]'); if (b) abrir(b.dataset.v) };
iniciar();
})();
