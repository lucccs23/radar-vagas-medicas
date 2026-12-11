# Radar de Vagas Médicas (Brasil)

Página com os concursos e processos seletivos **abertos** para médico no país, com busca por estado, cidade e raio.
Uma coleta automática roda todo dia às 6h30 (horário de Brasília) no GitHub Actions e atualiza `docs/dados/vagas.json`;
a página (`docs/index.html`, publicada pelo GitHub Pages) filtra tudo no navegador de quem abre.

## Fontes
- **PCI Concursos** [AGREGADOR]: listas de cargo de médico (país inteiro) e páginas regionais, de onde vêm UF e período de
  inscrição. Concurso com inscrição encerrada não entra.
- **Querido Diário** (Open Knowledge Brasil) [PORTAL OFICIAL via Querido Diário]: busca "médico" no texto dos diários
  oficiais municipais. Só ficam trechos de seleção aberta de pessoa (sem contrato com empresa, posse, resultado etc.).
- **Ministério da Saúde** [PORTAL OFICIAL]: publicações do Mais Médicos; ⭐ quando o título é de adesão de médicos.
- **IBGE**: municípios e centroides (`docs/dados/municipios.json`, gerado por `python municipios.py`).

## Limites (dizer a quem usa)
- "Generalista" é leitura do nome do cargo [INFERÊNCIA]. Quem decide se dá para se inscrever é o item de requisitos do edital.
- Distância em linha reta entre os centros dos municípios.
- O link do edital no PCI fica atrás de uma verificação anti-robô, que a coleta não contorna: a página leva ao anúncio.
- Órgãos sem cidade no nome (fundações, secretarias estaduais) aparecem para o estado todo.
- A página não guarda dado de ninguém.

## Rodar no PC
```
python coletor.py        # coleta (3 a 5 min)
python -m http.server 8765 --directory docs   # abre em http://localhost:8765
```
Os filtros de texto ficam em `filtros.py`.
