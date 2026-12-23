# Mapa da vacina mpox em São Paulo

- `site/`: a página e os dados.
- `coletar.py`: lê o De Olho na Fila, o Tem vacina aí? e o Observa Mpox e grava `site/dados/status.json`.
- `.github/workflows/atualizar.yml`: roda o coletor a cada 30 minutos e publica no GitHub Pages.

## 1. Teste a coleta no seu computador (comece aqui)

    pip install playwright
    playwright install chromium
    python coletar.py --diagnostico

O comando informa quantos locais reconheceu em cada fonte. Confira dois ou três com os sites originais.
- **De Olho na Fila:** leitura testada com respostas simuladas. Se vier zero, `diagnostico/respostas.json` mostra o formato real para o ajuste.
- **Tem vacina aí?:** a interpretação foi testada com os 21 cartões exibidos em 23/12/2026, e a navegação, com uma página simulada.
- **Observa Mpox:** o coletor usa só a situação e a hora do relato mais recente. Os depoimentos ficam no site original.

Basta uma fonte responder para o mapa atualizar.

Para ver o site: `python -m http.server -d site 8000` e abra http://localhost:8000

## 2. Publique

1. Crie um repositório público no GitHub com estes arquivos, na branch `main`.
2. Em Settings > Pages > Source, escolha **GitHub Actions**.
3. Em Actions, rode "Atualizar mapa".

O GitHub executa fora do Brasil. Se o painel funcionar no seu computador e vier vazio no GitHub,
use um servidor no Brasil ou um runner próprio (`runs-on: self-hosted`).

## Antes de ligar a coleta do Tem vacina aí?

Escreva para temvacinaai@gmail.com e combine o uso. O projeto já compartilha relatos com outros, sempre com crédito,
e pode oferecer um caminho melhor que a leitura da página. Cada coleta também entra na contagem de visitas deles.
Mantenha o crédito no rodapé e as regras de privacidade: relatos sobre doses para pessoas vivendo com HIV
aparecem só com o período do dia, e todo relato sai do mapa em até 24 horas.

## Como o mapa trata a informação

- Verde cheio: fontes indicam vacina, em leitura de até 3 horas. Verde vazado: leitura mais antiga.
- Amarelo: painel e relatos divergem, ou os relatos divergem entre si.
- Preto: fontes indicam falta de vacina. Cinza: falta informação das últimas 24 horas.
- Quando a coleta falha, a última leitura fica no ar com data e hora, por até 24 horas.
