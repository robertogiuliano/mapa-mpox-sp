# Mapa da vacina mpox em São Paulo

Site: https://robertogiuliano.github.io/mapa-mpox-sp/

| Parte | Função |
|---|---|
| `site/` | Página e dados. `regras.js` decide a situação de cada local, `app.js` cuida da tela. |
| `coletar.py` | Lê o Tem vacina aí? e o Observa Mpox (e o painel da prefeitura, em uso no Brasil) e grava `site/dados/status.json`. |
| `.github/workflows/atualizar.yml` | Testa, coleta e publica no GitHub Pages, das 7h07 às 19h37, a cada 30 minutos. |
| `testes/` | Testes do coletor, das regras (com casos aleatórios), da página e comparação com os sites originais. |

Em Settings > Pages > Source, use **GitHub Actions**.

## De onde vem o painel da prefeitura

O De Olho na Fila usa a API pública `deolhonafila-api.smsprefeiturasp.com.br/api/dados`. Ela responde a acessos do Brasil,
e a conexão expira em servidores de fora, como os do GitHub. Por isso há dois caminhos:

1. **Direto:** o navegador de quem visita o site, no Brasil, consulta a API ao abrir a página, no botão "Atualizar agora" (intervalo mínimo de 1 minuto) e a cada 5 minutos com a página visível.
2. **Cópia:** quando a consulta direta falha, vale a cópia da [página de Digo Gomes](https://share.orca.dev/a/_CzOA4kmyM-a), que traz fila e hora informada por cada posto. O link dela vence por volta de 22/01/2027; troque `URL_COPIA` em `coletar.py`. Com a página parada há mais de 90 minutos ou fora do ar, vale a cópia do Tem vacina aí?.

No Brasil, `python coletar.py` também lê o painel diretamente.

## Regras

- Vale a informação mais recente das últimas 24 horas. Informações com até 90 minutos de diferença contam juntas: se são opostas, o local "diverge".
- Verde cheio: até 3 horas. Verde vazado: mais antiga.
- Relato para pessoas vivendo com HIV aparece só com o período do dia, como na fonte. Depoimentos ficam no site original.
- Se uma fonte falha, a leitura anterior dela continua, com a hora original, por até 24 horas.

## Testes

    pip install playwright pytest && playwright install chromium
    python -m pytest -q testes
    node --test testes/regras.test.js
    python testes/pagina.py
    python testes/comparar_sites.py 8     # sorteia 8 locais e compara com os sites originais

## Manutenção

- Combine o uso dos dados com o Tem vacina aí? (temvacinaai@gmail.com) e com o Observa Mpox.
- O GitHub pausa agendamentos de repositórios públicos após 60 dias sem alterações. Reative em Actions.
- Os critérios de vacinação foram conferidos em 23/12/2026. Revise quando sair nova nota técnica.
