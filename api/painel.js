// Lê a API pública do De Olho na Fila a partir de São Paulo (região gru1, em vercel.json) e devolve só os postos com vacina mpox,
// no mesmo formato da prefeitura. Guarda a resposta por 2 minutos, para poupar o servidor municipal.
const API = process.env.API_PREFEITURA || 'https://deolhonafila-api.smsprefeiturasp.com.br/api/dados';
module.exports = async (req, res) => {
  res.setHeader('Access-Control-Allow-Origin', '*');
  try {
    const r = await fetch(API, { headers: { Accept: 'application/json', 'User-Agent': 'mapa-mpox-sp (github.com/robertogiuliano/mapa-mpox-sp)' }, signal: AbortSignal.timeout(8000) });
    if (!r.ok) throw new Error('HTTP ' + r.status);
    const dados = await r.json();
    if (!Array.isArray(dados) || !dados.length) throw new Error('formato inesperado');
    const texto = v => typeof v === 'string' ? v : JSON.stringify(v || {});
    res.setHeader('Cache-Control', 'public, s-maxage=120');
    res.status(200).json(dados.filter(u => /mpox|monkeypox|jynneos|mva|var[ií]ola/i.test(texto(u.vacinas)))
      .map(({ coordenadoria, distrito, unidade, endereco, indice_fila, last_info, vacinas }) => ({ coordenadoria, distrito, unidade, endereco, indice_fila, last_info, vacinas })));
  } catch (e) {
    res.setHeader('Cache-Control', 'no-store');
    res.status(502).json({ erro: 'A prefeitura está sem resposta agora.', detalhe: String(e.message) });
  }
};
