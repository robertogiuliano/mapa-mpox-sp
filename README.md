# Mapa da vacina mpox em São Paulo

Site: https://robertogiuliano.github.io/mapa-mpox-sp/

| Parte | Função |
|---|---|
| `site/` | Página e dados. `regras.js` decide a situação de cada local, `app.js` cuida da tela. |
| `coletar.py` | Lê o Tem vacina aí? e o Observa Mpox (e o painel da prefeitura, em uso no Brasil) e grava `site/dados/status.json`. |
| `.github/workflows/atualizar.yml` | Testa, coleta e publica no GitHub Pages, das 7h07 às 19h37, a cada 30 minutos. |
| `api/painel.js` | Lê a prefeitura a partir de São Paulo (Vercel, opcional). |
| `testes/` | Testes do coletor, das regras (com casos aleatórios), da página e comparação com os sites originais. |

Em Settings > Pages > Source, use **GitHub Actions**.

## De onde vêm os dados

**Fontes oficiais:** De Olho na Fila (vacina e fila), Estratégia de Vacinação Mpox de novembro de 2026 (locais) e GeoSampa (coordenadas e distritos). Leaflet, fonte tipográfica, distritos e locais estão neste repositório.

O painel usa a API pública `deolhonafila-api.smsprefeiturasp.com.br/api/dados`, que responde a acessos do Brasil. Nos servidores do GitHub, fora do país, a conexão expira. A ordem de consulta é:

1. **Navegador de quem visita**, direto na API: ao abrir, no botão "Atualizar agora" e a cada 5 minutos.
2. **Servidor do projeto em São Paulo** (`api/painel.js`), quando configurado. Atende também a coleta do GitHub.
3. **Cópia** feita pela [página de Digo Gomes](https://share.orca.dev/a/_CzOA4kmyM-a) (link até cerca de 22/01/2027, em `URL_COPIA`) ou pelo Tem vacina aí?.

### Ligar o servidor em São Paulo

1. Em vercel.com, entre com o GitHub, escolha **Add New > Project** e importe este repositório, com as opções padrão. O `vercel.json` já fixa a região de São Paulo (`gru1`).
2. Abra `https://SEU-PROJETO.vercel.app/api/painel`. Uma lista de postos confirma a leitura direta; a mensagem "sem resposta" indica que a prefeitura recusa esse servidor.
3. No GitHub, em **Settings > Secrets and variables > Actions > Variables**, crie `PAINEL_URL` com esse endereço.

Com isso, as cópias de terceiros ficam só de reserva.

## Regras

- A prefeitura decide, com o que o posto informou nas últimas 24 horas. Relatos mais novos que ela confirmam ou, se dizem o contrário, marcam "divergem".
- Locais fora do painel (Emílio Ribas, HC, Unifesp e CRT) usam os relatos, com aviso. Entre relatos, vale o mais recente, e os que estão a até 90 minutos dele contam juntos.
- Verde cheio: até 3 horas. Verde vazado: mais antiga.
- Relato para pessoas vivendo com HIV aparece só com o período do dia, como na fonte. Depoimentos ficam no site original.
- Se uma fonte falha, a leitura anterior dela continua, com a hora original, por até 24 horas.

## Testes

    pip install playwright pytest && playwright install chromium
    python -m pytest -q testes
    node --test testes/*.test.js
    python testes/pagina.py
    python testes/comparar_sites.py 8     # sorteia 8 locais e compara com os sites originais

## Manutenção

- Combine o uso dos dados com o Tem vacina aí? (temvacinaai@gmail.com) e com o Observa Mpox.
- O GitHub pausa agendamentos de repositórios públicos após 60 dias sem alterações. Reative em Actions.
- Os critérios de vacinação foram conferidos em 23/12/2026. Revise quando sair nova nota técnica.
