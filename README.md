# ARGOS 2.1

Mapa único da manutenção da rede de média e baixa tensão do Tocantins.

- `main`: código (geradores, mapa e testes).
- `gh-pages`: o site publicado, em https://lgrsv.github.io/argos-2.1/

Regra principal: a classe T1/T2/T3 de cada vão é calculada em um lugar só, e todas as telas, contas e planilhas leem dali.

Como atualizar:

- `python gera/tudo.py` refaz os dados e só troca os que valem se nenhum encolheu e todas as contas baterem.
- `python publica.py "o que mudou"` confere a privacidade e publica o site.
- `python noite.py` faz as duas coisas, e só quando chegou base nova.
- As regras ficam em `regras.json`. O passo a passo para leigo fica em `site/fluxograma/`.
- As pastas deste PC ficam em `local.json`, que não vai para o repositório (modelo em `local.exemplo.json`).
