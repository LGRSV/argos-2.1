// O passo a passo de cada caixa. p = passo; q = pergunta (sai: qual resposta sai do caminho, e para onde); r = caminhos possíveis
// p: [título, explicação, como o sistema faz]   q: [pergunta, explicação, como o sistema faz, 'sim' ou 'não' que sai, o que acontece]
const REGRAS = {
gis: {n: 'GIS da rede', f: 'É o cadastro da rede: onde está cada poste, cada fio, cada chave e cada trafo.', s: [
  ['p', 'Abre os arquivos do GIS', 'Só para ler. O ARGOS nunca escreve no GIS.', 'abre em modo leitura'],
  ['p', 'Lê vão por vão', 'Vão é o pedaço de fio entre dois postes. São 945.728 vãos de média tensão (94.255 km) e 1.222.617 de baixa (26.257 km).', 'tabela de vãos → 1 linha por vão'],
  ['q', 'O vão está marcado como removido?', 'Rede que foi desmontada continua no cadastro com essa marca.', 'Estado = "Removed"', 'sim', 'Fica fora do mapa e das contas'],
  ['q', 'O vão tem alimentador?', 'Sem alimentador não dá para saber de onde vem a energia.', 'Alimentador vazio', 'não', 'Fica fora e entra na lista de erros de cadastro'],
  ['p', 'Guarda o que interessa', 'Código, alimentador, fase, metros, postes das pontas e o desenho.', 'código do vão = a chave de tudo']],
  c: ['Se o GIS está errado, o ARGOS não inventa: coloca na lista de erros de cadastro, que sai em Excel no menu do mapa.', 'O código do vão nunca muda de lugar. É nele que OS e NAE ficam presas.']},

os: {n: 'OS_STATUS', f: 'É a planilha com todas as ordens de serviço: o que foi feito, quando, por quem e em qual ativo.', s: [
  ['p', 'Procura o arquivo mais novo', 'No PC e no OneDrive. Vale a data do último serviço dentro do arquivo, não o dia em que ele foi salvo.', 'maior data dentro da base'],
  ['p', 'Tira as linhas repetidas', 'A mesma OS pode vir em várias linhas. Fica só a linha com a execução mais recente.', 'mesma equipe + mesmo número → 1 linha'],
  ['q', 'A OS foi cancelada?', 'Cancelada não é serviço feito nem serviço a fazer.', 'SITUACAO = "CANCELADA"', 'sim', 'Sai de tudo: mapa, contas, listas e Excel'],
  ['r', 'Que tipo de serviço é?', 'Cada tipo tem regra própria.', [
    ['Limpeza de faixa', 'Tipo "LIMPEZA DE FAIXA"', 'faixa'], ['Inspeção', 'Equipe com IN no código', 'insp'],
    ['Manutenção que a inspeção gerou', 'Nasceu de uma inspeção', 'gerada'], ['Manutenção executada', 'Corretiva (MC) ou preventiva (MP)', 'exec']]]],
  c: ['É uma base só para as quatro. Todas ficam sempre com a mesma data.', 'Dela NÃO sai a NAE. A NAE vem só da Crítica.', 'Telefone, CPF, e-mail e nome de pessoa nunca vão para o site.'],
  e: 'A base de 12/12/2026 tem 571.596 linhas, de janeiro de 2014 até aquele dia.'},

cri: {n: 'Crítica', f: 'É a base dos desligamentos: cada vez que faltou energia, onde foi, quanto durou e por quê. É a única base da NAE.', s: [
  ['p', 'Junta os arquivos de todos os meses', 'De janeiro de 2023 até o último dia que existir.', '1 arquivo por mês'],
  ['q', 'O mesmo passo veio em dois arquivos?', 'Acontece na virada do mês.', 'mesma ocorrência + mesmo passo', 'sim', 'Conta uma vez, pelo arquivo do mês certo'],
  ['p', 'Guarda cada ocorrência', 'Ativo, dia e hora, causa, clientes sem energia e duração.', '1 linha por passo de manobra'],
  ['p', 'Leva para o alimentador do ativo', 'Se o ativo mudou de alimentador, vale o de hoje no GIS. O painel diz quantas a Crítica lança em outro.', 'ativo no GIS → alimentador']],
  c: ['A Crítica nunca muda trecho, faixa, inspeção ou manutenção.', 'O texto livre da ocorrência não é publicado.', 'Setembro de 2026 pode estar menor: 3.363 registros foram expurgados por emergência.']},

out: {n: 'Outras bases', f: 'Informações que entram por cima da rede. Cada uma tem a sua data.', s: [
  ['p', 'Queimadas', 'Focos de calor vistos por satélite, atualizados ao longo do dia, com a distância até a rede.', 'foco perto do vão → aviso no trecho'],
  ['p', 'Podas urbanas', 'Situação de cada quadra em Palmas, Araguaína e Gurupi. Continua na página do ARGOS 2.0, com atalho no menu.', 'OS de poda + quadra'],
  ['p', 'Solicitações do app', 'Pedidos de limpeza feitos no aplicativo, do ativo inicial ao final. Aparecem com a Faixa ou a Prioridade ligada. O texto livre não é publicado, porque às vezes cita cliente.', 'mesmo caminho da OS na rede'],
  ['p', 'VERA', 'Vegetação já mapeada em cada cidade. Continua na página do ARGOS 2.0, com atalho no menu.', 'km mapeado por classe'],
  ['p', 'Clientes', 'Quantidade de unidades consumidoras ligadas em cada trafo. Sem nome nem cadastro.', 'soma por trafo → trecho']],
  c: ['Nenhuma delas muda a classe nem a limpeza de faixa.']},

rede: {n: 'Rede', f: 'Liga os vãos uns nos outros e descobre o caminho da energia, do disjuntor até a ponta.', d: 'rede', s: [
  ['p', 'Junta as pontas que se tocam', 'Dois vãos estão ligados quando a ponta de um é exatamente a ponta do outro.', 'mesma ponta, com precisão de 1 milímetro'],
  ['p', 'Usa os jumpers', 'Jumper é o fio curto que liga dois vãos no mesmo poste. Às vezes são dois jumpers seguidos.', 'jumper une as duas pontas, mesmo que uma seja outro jumper'],
  ['q', 'Tem chave aberta no caminho?', 'Na chave aberta a energia não passa. É onde um alimentador acaba e o outro começa.', 'chave NA solta a ponta do vão', 'sim', 'O caminho para ali'],
  ['q', 'Sobrou ponta solta?', 'Às vezes falta um jumper no cadastro.', 'outro pedaço a até 3 m, no mesmo poste', 'sim', 'Liga se estiver colado. Se não, a publicação trava'],
  ['p', 'Acha o começo do alimentador', 'É o ponto do disjuntor. Tem que ser antes da primeira chave.', 'lista de disjuntores; conferida com o sentido de cada chave do GIS'],
  ['p', 'Sai andando do disjuntor', 'Vai de vão em vão até todas as pontas. Assim sabe o que está antes e o que está depois de cada chave.', 'menor caminho a partir do disjuntor'],
  ['p', 'Põe os ativos no lugar', 'Chave, trafo e regulador entram no ponto da rede onde estão.', 'ponto exato; senão, o mais perto até 30 m']],
  c: ['Dois fios no mesmo poste não estão ligados só por isso.', 'Um alimentador só encosta no outro em chave aberta.'],
  e: 'Hoje: 945.728 vãos, 328 alimentadores e 88.179 chaves no lugar. Nenhum pedaço sem ligação e nenhuma chave com o sentido virado.'},

classe: {n: 'Classe T1, T2 e T3', f: 'Diz a classe de cada vão olhando a proteção que vem antes dele. É calculada aqui e em nenhum outro lugar.', d: 'classe', s: [
  ['p', 'Sai do disjuntor como T1', 'Tudo que vem logo depois do disjuntor começa como T1.', 'primeiro vão = T1'],
  ['q', 'Passou por um religador 79?', 'Religador é a chave que desliga e religa sozinha. Só o que começa com 79 abre T2.', 'tipo religador E número começa com 79 E saída trifásica', 'sim', 'Dali para a frente é T2'],
  ['q', 'Passou por proteção com elo?', 'Elo é o fio que queima dentro do fusível. Vale para fusível com elo e para religador que não é 79.', 'elo no padrão 10K, 1H, 25T... OU religador 40, 41, 42', 'sim', 'Dali para a frente é T3'],
  ['q', 'É faca, lâmina ou chave sem elo?', 'Elas só abrem e fecham, não protegem.', 'sem elo ou LAM', 'sim', 'Continua a classe que já vinha'],
  ['q', 'O vão está no caminho até a próxima subestação?', 'O caminho tem que ser trifásico do começo ao fim e só pode ter religador que começa com 79. Fusível com elo, religador que não é 79 ou um pedaço de uma fase no meio tira o T1 desse caminho.', 'disjuntor → religadores 79 → chave aberta → outro disjuntor, tudo trifásico', 'sim', 'O caminho inteiro é T1'],
  ['q', 'O vão está no caminho até outra cidade?', 'Do disjuntor até a área urbana de outro município, com pelo menos 200 m de rede do alimentador lá dentro. Para no primeiro vão de uma fase ou na primeira proteção que não seja religador 79.', 'disjuntor → religadores 79 → área urbana de outro município', 'sim', 'O caminho é T1'],
  ['q', 'A proteção é de verdade?', 'Três casos não abrem T3: elo que não aguenta 5 vezes a carga dos trafos depois dele (cadastro errado), proteção que tem religador 79 depois dela e o primeiro fusível a menos de 300 m de um religador 79. Fusível religador com lâmina ou sem elo também não abre.', 'carga dos trafos ÷ corrente do elo; religador 79 abaixo; metros até o religador', 'não', 'Continua a classe que já vinha'],
  ['q', 'O vão é monofásico?', 'Uma fase só.', 'fase = A, B ou C', 'sim', 'É T3 em qualquer lugar'],
  ['p', 'Derivação sem chave segue a linha', 'Ramal que sai sem nenhum dispositivo fica com a classe de onde saiu.', 'sem dispositivo → mesma classe'],
  ['p', 'Guarda o motivo', 'O painel do trecho diz em que ativo ele começa e que proteção vem antes.', 'classe + ativo que decidiu']],
  c: ['Cada vão tem uma classe só, igual em todas as telas.', 'Contar ativo, OS ou NAE nunca muda a classe.', 'Regra nova só entra com o seu ok, com mapa de antes e depois.'],
  e: 'No Guaraí (LD04038009), depois do religador 7901105009 é T2, e os ramais com fusível são T3.', l: ['../perguntas/', 'Ver as decisões que faltam']},

trecho: {n: 'Trechos', f: 'Junta os vãos seguidos da mesma classe num trecho, com nome, começo e fim.', d: 'classe', s: [
  ['p', 'Começa um trecho em cada proteção', 'O disjuntor começa o T1, cada religador 79 começa um T2 e cada fusível começa um T3.', 'mudou a classe ou a proteção → trecho novo'],
  ['p', 'Dá o nome', 'O do disjuntor é T1. Os outros recebem letra pela distância: T2-A, T2-B, T3-A...', 'mais perto do disjuntor = letra A'],
  ['p', 'Marca o ativo de início', 'É a proteção que abriu o trecho. Onde a linha só vira monofásica, sem chave, aparece o poste da derivação e a proteção que vem antes.', 'proteção → poste → "derivação" quando o GIS não tem o poste'],
  ['p', 'Marca o ativo de fim', 'São as próximas proteções. Se não tiver mais nenhuma, é "fim de linha" com o número do poste.', 'fim do T1 = começo do T2'],
  ['q', 'O trecho nasceu sem proteção?', 'Acontece quando o ramal só virou T3 porque ficou monofásico.', 'sem dispositivo na entrada', 'sim', 'Mostra o poste da derivação e a proteção de cima'],
  ['p', 'Soma o que tem nele', 'Km, fases, municípios, urbano ou rural.', 'soma dos vãos']],
  c: ['O nome pode mudar quando a classe muda. Por isso OS e NAE ficam presas ao vão e ao ativo, nunca ao nome do trecho.']},

serv: {n: 'OS na rede', f: 'Pega cada OS da OS_STATUS e descobre que pedaço da rede ela atendeu. Escolha o tipo para ver a regra dele.', s: [
  ['r', 'Qual OS você quer entender?', '', [
    ['Limpeza de faixa', 'Que pedaço foi limpo, quando e quando vence', 'faixa'], ['Inspeção', 'Que pedaço foi inspecionado', 'insp'],
    ['Manutenção que a inspeção gerou', 'O que nasceu de cada inspeção', 'gerada'], ['Manutenção executada', 'O que foi feito, por departamento', 'exec'],
    ['O caminho na rede', 'Do ativo inicial ao final, ou até o fim do ramal', 'caminho']]]],
  c: ['As quatro usam o mesmo caminho na rede. Mudou o caminho, muda nas quatro.']},

faixa: {n: 'Limpeza de faixa', f: 'Descobre que pedaço da rede já teve o mato cortado, quando foi e quando vence.', v: 'serv', s: [
  ['q', 'É OS de limpeza de faixa?', 'Olha o tipo de serviço.', 'DESCESQUEMA = "MC - LIMPEZA DE FAIXA RD" ou "LD"', 'não', 'Vai para inspeção ou manutenção'],
  ['q', 'É cópia de uma inspeção?', 'A descrição começa com "VEGETAÇÃO >" e não tem número de obra.', 'descrição copiada da inspeção', 'sim', 'Não conta, nem como feita nem como criada'],
  ['q', 'É de pagamento, medição ou espelho de outra OS?', 'Foi aberta só para pagar uma parte ou medir, e cita a principal.', 'texto de pagamento + número de outra OS que existe na base', 'sim', 'Fica dentro da principal e o km não soma de novo'],
  ['q', 'Já foi executada?', 'Aqui entram as OS de qualquer equipe.', 'SITUACAO = "EXECUTADA"', 'não', 'Aparece como criada (tracejado) ou pendente (pontilhado)'],
  ['q', 'A equipe é uma das 8 ETO-RD?', 'Só elas contam como limpeza feita: PA, PS, PO, GR, AR, AG, GU e DP.', 'CODEQUIPE começa com ETO-RD-PA, PS, PO...', 'não', 'Não conta como limpeza feita'],
  ['p', 'Acha a data', 'Vale o fim da execução. Se o fim veio mais de 60 dias depois do início, foi fechamento em lote e vale o início.', 'FIM_EXEC; se passar de 60 dias, INICIO_EXEC'],
  ['q', 'É de 2022 em diante?', 'Limpeza de 2021 para trás não aparece.', 'ano ≥ 2022', 'não', 'O vão fica "Sem registro"'],
  ['p', 'Acha o pedaço da rede', 'Do ativo inicial ao final, ou até o fim do ramal.', 'usa "O caminho na rede"', 'caminho'],
  ['q', 'Outra OS já limpou esse pedaço no mesmo ano?', 'Acontece quando a mesma limpeza foi lançada em duas OS.', 'mesmo vão + mesmo ano', 'sim', 'As duas aparecem na lista, mas os km contam só na primeira'],
  ['p', 'Grava a data em cada vão', 'Se o vão já tinha sido limpo antes, fica a limpeza mais nova dele.', 'data mais recente por vão'],
  ['p', 'Calcula o vencimento', 'T1 vence em 36 meses, T2 em 48 e T3 em 60.', 'data da limpeza + prazo da classe'],
  ['r', 'Qual é a situação do vão hoje?', '', [['Em dia', 'Falta mais de 12 meses'], ['Vence em breve', 'Falta até 12 meses'], ['Vencida', 'O prazo já passou'], ['Sem registro', 'Nenhuma limpeza desde 2022']]]],
  c: ['Cada vão tem a sua data. Limpeza nova num pedaço não esconde o pedaço vencido.', 'A situação do trecho inteiro é a pior que ocupe mais de 10% dele ou 300 metros.', 'Os km de todas as situações somam o total da rede.'],
  e: 'OS com a chave 3300345265 até o fim do ramal: a OS diz 18 km e a rede deu 18,0 km, em 147 vãos, tudo T3.'},

insp: {n: 'Inspeção', f: 'Descobre que pedaço da rede a equipe de inspeção já percorreu e quando.', v: 'serv', s: [
  ['q', 'A equipe tem IN no código?', 'São as equipes de inspeção: ETO-INAR, INPA, INGU, INPS, INDP e INGR.', 'CODEQUIPE contém "-IN"', 'não', 'Não é inspeção'],
  ['q', 'Já foi executada?', '', 'SITUACAO = "EXECUTADA"', 'não', 'Entra só na lista, marcada como aberta'],
  ['q', 'É de subestação?', 'Aqui só interessa a rede.', 'tipo termina em "- SE"', 'sim', 'Fica fora'],
  ['q', 'É de 2022 em diante?', '', 'ano ≥ 2022', 'não', 'Fica fora'],
  ['q', 'É inspeção mesmo?', 'Às vezes a equipe de inspeção faz um conserto no caminho.', 'tipo começa com "INSP"', 'não', 'Pinta só os vãos do poste onde o conserto foi feito'],
  ['p', 'Acha o ativo inicial', 'É o ELEMENTO da OS. Se for o próprio alimentador, a inspeção cobre ele inteiro.', 'ELEMENTO da OS'],
  ['p', 'Pinta até o ativo final', 'Vai do ativo inicial até as próximas chaves. Se não tiver chave depois, vai até o fim do ramal.', 'próxima chave = ativo final', 'caminho'],
  ['p', 'Grava a data em cada vão', 'Vale a inspeção mais nova. O mapa pinta pelo ano, com um ponto vermelho no começo e em cada fim.', 'data mais recente por vão'],
  ['p', 'Procura o que ela gerou', 'As OS de manutenção que nasceram dessa inspeção.', 'usa a regra ao lado', 'gerada']],
  c: ['Alimentador sem inspeção mostra 0 km, e não "sem dados".', 'A inspeção não limpa faixa nem muda vencimento.'],
  e: 'ETO-INPS01 000518/2026, feita em 27/05/2026 no LD01051035.'},

gerada: {n: 'Manutenção que a inspeção gerou', f: 'Mostra o que saiu de cada inspeção: que OS nasceram dela e se já foram feitas.', v: 'serv', s: [
  ['p', 'Pega o número da tarefa da inspeção', 'Toda OS tem um número de tarefa.', 'TASK da inspeção'],
  ['p', 'Procura as OS que nasceram dela', 'Cada OS guarda qual foi a tarefa anterior. Se for a da inspeção, nasceu dela.', 'PREVIOUSTASK = TASK da inspeção'],
  ['q', 'Já foi executada?', '', 'SITUACAO = "EXECUTADA"', 'sim', 'Executada no prazo ou fora do prazo, comparando com a data limite'],
  ['q', 'A OS feita tem data limite na base?', 'Sem ela não dá para dizer se foi no prazo.', 'DATA_LIMITE vazia', 'não', 'Aparece como "Feita, sem prazo na base"'],
  ['q', 'O prazo já passou?', 'Ainda não foi feita.', 'DATA_LIMITE antes de hoje', 'sim', 'Vencida'],
  ['p', 'Sobrou: está no prazo', 'Ainda não foi feita, mas a data limite não chegou.', 'no prazo'],
  ['p', 'Mostra as duas juntas', 'No mapa, cada OS gerada é um pino. A lista diz de que inspeção ela nasceu.', 'liga as duas OS'],
  ['p', 'Sem a tarefa anterior, não liga', 'A equipe pode ter aberto pelo tablet. Aí a OS aparece só na manutenção.', 'PREVIOUSTASK vazia']],
  c: ['O poste fica com a cor da pior situação dele.'],
  e: 'A ETO-INPS01 000518/2026 gerou 39 manutenções já feitas. Uma delas: ETO-RD-PO 001501/2026, de isolador, em 30/09/2026.'},

tmb: {n: 'Base do TMAE', f: 'O arquivo que diz quanto tempo levou cada atendimento de emergência.', s: [
  ['p', 'Lê um arquivo por mês', 'São os mesmos que alimentam o diagnóstico enviado ao Sandro.', 'TMAE_MMAAAA'],
  ['q', 'O número da ocorrência se repete?', '', 'mesmo número', 'sim', 'Vale a primeira linha, as outras saem'],
  ['p', 'Fica no mês em que foi aberta', 'Mesmo que a equipe só termine no mês seguinte.', 'data de abertura']],
  c: ['Texto livre e nome de quem lançou não vão para o site.']},

tma: {n: 'TMAE na rede', f: 'Mostra quanto tempo a equipe leva para atender uma emergência e onde esse tempo é gasto.', s: [
  ['p', 'Conta os atendimentos', 'Cada ocorrência vale 1, seja de um trafo ou de uma casa só.', '1 número = 1 atendimento'],
  ['r', 'Que tipo de atendimento é?', 'As mesmas cinco partes da planilha do diagnóstico.', [['Um consumidor só', 'Não tem lugar na rede: conta no alimentador'], ['Baixa tensão ou subestação', 'Coletivo, fora da média tensão'], ['Improcedente', 'A equipe foi e não havia defeito'], ['Dia crítico', 'Média tensão em dia de temporal'], ['MT no Painel', 'O que sobra da média tensão']]],
  ['p', 'Divide o tempo em três', 'Preparar para sair (TMP), chegar no local (TMD) e consertar (TME).', 'TMP + TMD + TME = tempo do atendimento'],
  ['p', 'Acha o ativo e o trecho', 'A mesma regra da NAE: religador e fusível no trecho que abrem, trafo onde está, disjuntor no T1.', 'código do ativo'],
  ['q', 'O código não existe mais?', 'Por exemplo, o fusível 03 que virou fusível religador 33.', 'mesmo final de número no alimentador', 'sim', 'Vale o ativo que entrou no lugar'],
  ['p', 'Tira a média', 'No polo, na regional e no estado, soma todos os minutos antes de dividir.', 'minutos ÷ atendimentos']],
  c: ['Entram todas as causas. O botão "Só vegetação" deixa só árvore e eucalipto. O número não é o da NAE: um conta atendimento, a outra conta desligamento.', 'No mapa, o número é a quantidade e a cor é o tempo médio.'],
  e: 'Em 2026, até 06/12: 106.050 atendimentos e 598 min em média. Só a MT no Painel: 37.872 atendimentos e 701 min.'},

exec: {n: 'Manutenção executada', f: 'Mostra tudo que foi consertado ou prevenido em cada ativo, e por qual departamento.', v: 'serv', s: [
  ['q', 'É manutenção?', 'Corretiva, preventiva ou serviço do DMSL.', 'tipo começa com "MC", "MP" ou "DMSL"', 'não', 'Não entra'],
  ['q', 'Já foi executada?', '', 'SITUACAO = "EXECUTADA"', 'não', 'Não conta como manutenção feita'],
  ['q', 'É a mesma OS aberta duas vezes?', 'A distribuidora e a contratada abrem o mesmo serviço.', 'mesmo tipo, ativo, data e descrição; ou equipes diferentes com o mesmo início e fim até o segundo', 'sim', 'Conta uma vez só'],
  ['r', 'De qual departamento é?', 'Testa nesta ordem e para na primeira que servir.', [
    ['DMSL', 'A equipe executora diz DMSL, ou o tipo é "DMSL - ..."'], ['DEOP', 'A equipe executora é DEOP, ou a descrição diz "NAE DEOP"'],
    ['DCMD', 'A equipe executora é outra: linha viva ou linha morta'], ['Sem equipe executora', 'Vale o código: ETO-OP é DEOP; ETO-SE, TL, LT, PROT são DMSL; o resto é DCMD']]],
  ['p', 'Acha o ativo', 'Primeiro o poste ou ativo da ESTRUTURA. Sem ele, o ELEMENTO.', 'ESTRUTURA → ELEMENTO'],
  ['q', 'A equipe é de inspeção?', '', 'equipe com -IN', 'sim', 'Já está na inspeção: não conta de novo'],
  ['q', 'Achou no mapa?', '', 'ativo existe no GIS', 'não', 'Aparece na linha "Sem lugar no mapa"'],
  ['q', 'O serviço foi num religador ou fusível?', '', 'a chave abre um trecho', 'sim', 'Conta no trecho que ela abre, igual à NAE'],
  ['p', 'Soma no ativo e no trecho', 'Um símbolo por ativo, na cor do ano do último serviço, com a quantidade.', 'conta por ativo, trecho, ano e departamento']],
  c: ['Os botões DCMD, DEOP e DMSL tiram as OS do mapa, dos totais e do relatório ao mesmo tempo.']},

caminho: {n: 'O caminho na rede', f: 'Descobre exatamente quais vãos a OS atendeu, andando pela rede como a equipe andou.', v: 'serv', d: 'caminho', s: [
  ['p', 'Procura o ativo inicial', 'Primeiro na descrição da OS ("Chave inicial 8840224002"). Se não tiver, usa o ELEMENTO. Se não tiver, o poste. A chave final nunca vira começo.', 'descrição → ELEMENTO → ESTRUTURA'],
  ['q', 'O ativo foi trocado?', 'A chave nova mantém o final do número: o fusível 0310506076 virou o religador 3310506076.', 'não existe mais, ou ficou aberta ao lado da nova → mesmo final no alimentador', 'sim', 'Usa a que está no GIS hoje'],
  ['q', 'É religador da subestação?', 'Como 454R050. Ele não está na rede do GIS.', 'número com R ou RL no meio', 'sim', 'Vale a saída do alimentador'],
  ['q', 'O ativo existe no GIS?', '', 'procura pelo número', 'não', 'Vai para a lista "sem localização", com o motivo'],
  ['r', 'O que a OS diz sobre o fim?', 'É aqui que o caminho muda.', [
    ['Tem ativo final', 'Anda pela rede do inicial até o final e para nele. Nunca passa do final', '', 'final'],
    ['"Até o final do ramal"', 'Vai do ativo inicial até todas as pontas depois dele', '', 'ramal'],
    ['Só o ativo e os km', 'Pinta a partir do ativo, os vãos mais perto primeiro, até completar os km', '', 'km'],
    ['Só o ativo', 'Vai até a próxima chave', '', 'chave'],
    ['Serviço num ponto', 'Fica no poste ou no ativo, sem pintar a linha', '', 'ponto']]],
  ['p', 'Sem ativo final, só desce', 'O caminho vai para longe do disjuntor. Com ativo final, segue o fio entre os dois, mesmo que suba um pedaço.', 'usa o sentido da rede'],
  ['q', 'O caminho deu bem menos km que a OS?', 'Quando a OS diz "toda a rede", faltam os ramais do meio.', 'menos de dois terços do km escrito', 'sim', 'Completa com os ramais que saem entre o inicial e o final'],
  ['q', 'A OS diz "toda a rede trifásica"?', '', 'texto da descrição', 'sim', 'Pinta só os vãos trifásicos'],
  ['q', 'O km da rede bate com o km da OS?', 'Compara os dois números.', 'entre metade e o dobro', 'não', 'Marca "Revisar" e entra na lista para conferir'],
  ['p', 'Corta por classe', 'Soma quantos km caíram em T1, em T2 e em T3.', 'km por classe, vão a vão']],
  c: ['O caminho segue o fio, nunca uma linha reta no mapa.', 'Se a classe mudar amanhã, os km da OS mudam de classe sozinhos, porque ela está presa ao vão.'],
  e: 'Chave 8840224002 até 8822651123: a OS diz 27 km e a rede deu 25,7 km, em 184 vãos, tudo T1. No teste com 100 OS "até o final do ramal", 78 ficaram entre 80% e 125% do km da OS.'},

nae: {n: 'NAE na rede', f: 'Liga cada desligamento por vegetação ao ativo que atuou e ao trecho certo. Vem só da Crítica.', d: 'nae', s: [
  ['q', 'A causa é vegetação?', 'Conta Árvore, de qualquer porte, e Eucalipto. "Árvore no ramal" e "poda de árvores" ficam fora.', 'causa Meio Ambiente E subcausa Árvore ou Eucalipto', 'não', 'Não entra na NAE do ARGOS'],
  ['q', 'A ocorrência é de baixa tensão?', 'A NAE do mapa conta só a média tensão.', 'origem BT na Crítica', 'sim', 'Fica fora da NAE'],
  ['p', 'Junta os passos da mesma ocorrência', 'Religar a rede pode levar vários passos. Tudo isso é um desligamento só.', '1 ocorrência = 1 NAE'],
  ['q', 'O ativo existe no GIS?', 'Procura pelo número do ativo.', 'número da Crítica = número do GIS', 'não', 'Procura o de mesmo final de número. Sem ele, conta na linha "Sem lugar no mapa"'],
  ['r', 'Que ativo atuou?', 'É isso que decide o trecho.', [['Disjuntor', 'Conta no T1'], ['Religador ou fusível', 'Conta no trecho que ele abre'], ['Trafo e outros', 'Conta no trecho onde está ligado'], ['Subestação', 'Fica à parte, fora dos trechos']]],
  ['q', 'O mesmo evento veio em dois alimentadores?', 'Mesmo ativo, mesmo dia e mesma hora.', 'ativo + dia + hora iguais', 'sim', 'Conta 1 no trecho'],
  ['p', 'Calcula o CHI', 'Clientes sem energia vezes o tempo parado, passo a passo.', 'soma de clientes × horas'],
  ['q', 'O passo foi expurgado por emergência?', 'A mesma ocorrência pode ter passo que vale e passo expurgado.', 'DEC do passo vazio na Crítica', 'sim', 'A ocorrência conta na NAE, mas esse passo vale 0 no DEC e no FEC'],
  ['p', 'Soma no trecho', 'A NAE do trecho é a soma de todos os ativos dele.', '1 do trafo + 1 da chave = 2']],
  c: ['Se a classe mudar, a NAE muda de trecho sozinha, porque está presa ao ativo.', 'O total do alimentador e a soma dos trechos têm de fechar na tela. Se houver diferença, a tela explica.']},

tab: {n: 'Tabela única', f: 'Um lugar só com tudo de cada vão e de cada ativo. É como uma planilha em que cada linha é um vão.', s: [
  ['p', 'Uma linha por vão', 'Código, alimentador, trecho, classe e o motivo dela, fase, metros, município, urbano ou rural, última limpeza e última inspeção.', '945.728 linhas'],
  ['p', 'Uma linha por ativo', 'Número, tipo, alimentador, trecho, classe, o que ele abre, elo, carga, OS e NAE.', 'chaves, religadores, trafos, reguladores...'],
  ['p', 'Uma linha por OS e por ocorrência', 'Cada uma com os vãos e o ativo onde ela caiu.', 'ligada pelo código, nunca pelo nome do trecho'],
  ['p', 'Todas as telas leem daqui', 'Mapa, painel, relatório e Excel não fazem conta própria.', 'mudou aqui, mudou em tudo']],
  c: ['Era isto que faltava no 2.0: lá existem três classificações ao mesmo tempo, uma em cada tela.']},

conf: {n: 'Conferência', f: 'Antes de publicar, o sistema confere as contas sozinho. Se uma não bater, nada vai para o site e você recebe um aviso.', s: [
  ['q', 'T1 + T2 + T3 dá o total da rede?', '', 'soma das classes = soma dos vãos', 'não', 'Trava'],
  ['q', 'A classe é a mesma em todas as telas?', 'Compara mapa, painel, relatório e Excel, vão por vão.', 'zero diferença', 'não', 'Trava'],
  ['q', 'Tem vão monofásico em T1 ou T2?', '', 'zero vão', 'sim', 'Trava'],
  ['q', 'Tem T2 que começa sem religador 79?', '', 'zero trecho', 'sim', 'Trava'],
  ['q', 'Os km da faixa fecham com o total?', 'Anos mais "sem registro".', 'diferença de até 0,1%', 'não', 'Trava'],
  ['q', 'O total de OS e de NAE é o da base?', '', 'site = arquivo de origem', 'não', 'Trava'],
  ['q', 'Algum dado encolheu desde ontem?', 'Pode ser base cortada ou arquivo errado.', 'queda acima de 3%', 'sim', 'Trava e mostra o que mudou'],
  ['q', 'Tem telefone, CPF, e-mail ou senha nos arquivos?', '', 'varre tudo que vai ser publicado', 'sim', 'Trava'],
  ['q', 'As telas abrem e os botões funcionam?', 'Quando a tela muda, um roteiro abre o site e repete os casos que já deram erro.', 'PC e celular', 'não', 'Não publica']],
  c: ['Se travar, o site continua com a versão anterior, inteira. Nunca fica metade nova e metade velha.']},

mapa: {n: 'Mapa único', f: 'Um mapa só, de satélite, na tela inteira, com a cara da Clássica. Nada abre em outra página.', s: [
  ['p', 'Abre com a rede inteira', 'Todos os vãos do estado num arquivo só, lido aos pedaços.', 'testado: abre em 0,7 segundo'],
  ['q', 'O botão da classe está ligado?', 'T1, T2, T3 e BT ficam no alto.', 'vale para todas as camadas', 'não', 'Some tudo dela: linha, ativo, ponto e km'],
  ['r', 'Qual camada está ligada?', 'Dá para ligar mais de uma.', [['Rede', 'Cor da classe: T1 azul, T2 verde, T3 amarelo'], ['Faixa', 'Cor do ano da limpeza, ou da situação'], ['Prioridade', 'Cor de P1 a P4 e o lugar na fila'], ['Inspeção', 'Cor do ano da inspeção'], ['Insp→manut', 'Pontos pela situação da OS'], ['Manutenção', 'Símbolo por ativo, por departamento'], ['NAE', 'Selo com a quantidade no trecho e no ativo'], ['Queimadas', 'Focos perto da rede']]],
  ['p', 'Abre o alimentador no próprio mapa', 'Clicar no trecho acende o alimentador ali mesmo, no mapa grande. Não abre outra página nem outro mapa. Cada um aberto ganha um chip no alto, com o nome.', 'um mapa só, pode abrir vários'],
  ['p', 'Tira o alimentador', 'No chip: o olho esconde e o × tira. Clicar no vazio solta o trecho.', 'um chip por alimentador'],
  ['p', 'Mostra os ativos conforme chega perto', 'De longe só subestação e religador. De perto, chaves, trafos e postes.', 'subestação aparece sempre']],
  c: ['Camada nova já nasce com T1, T2, T3 e BT, legenda, clique e Excel. Isso é do mapa, não da camada.']},

painel: {n: 'Painel do alimentador e do polo', f: 'O resumo do alimentador, do polo, da regional ou do Tocantins ao lado do mapa.', s: [
  ['r', 'O que você quer ver?', '', [['Um alimentador', 'Clica nele no mapa ou busca pelo código'], ['Um polo ou regional', 'Escolhe lá em cima, junto do T1, T2 e T3'], ['Um município', 'Escolhe lá em cima ou clica no nome dele: conta só o que está dentro'], ['O Tocantins', 'A mesma lista, a primeira opção']]],
  ['p', 'No polo, mostra os indicadores', 'NAE, DEC, FEC, faixa vencida ou sem registro, manutenção, inspeção e OS geradas vencidas. Clicar num deles muda o mapa e põe os alimentadores em ordem.', 'soma dos alimentadores do polo'],
  ['p', 'Calcula o DEC e o FEC do polo', 'Consumidor × hora e consumidores interrompidos, divididos pelos consumidores do polo. Não é a soma do DEC de cada conjunto.', 'consumidor × hora ÷ consumidores'],
  ['p', 'Mostra as classes', 'Quantos trechos e quantos km tem em T1, T2, T3 e BT.', 'soma da tabela única'],
  ['p', 'Mostra a faixa', 'Por ano ou por vencimento, com os km de cada classe. Vence na data exata da última limpeza mais o prazo da classe.', 'mesma conta do mapa'],
  ['p', 'Calcula a taxa de cobertura do T1 de faixa', 'T1 fora da cidade com limpeza nos últimos 36 meses, dividido por todo o T1 fora da cidade. Cada vão conta uma vez.', 'km de T1 rural limpos ÷ km de T1 rural'],
  ['p', 'Mostra OS, inspeção e NAE', 'Cada uma com a sua lista. Clicar leva ao lugar no mapa.', 'mesma lista do Excel'],
  ['p', 'Lista os trechos', 'Na ordem da rede, do maior para o menor ou pela última limpeza.', 'você escolhe a ordem'],
  ['p', 'Abre o trecho', 'Ativo de início e de fim, km, fases, municípios, última limpeza e última inspeção.', 'clique no trecho']],
  c: ['Com vários alimentadores abertos, o painel mostra um por vez. O chip escolhido manda.']},

sel: {n: 'Ctrl+M e relatórios', f: 'Escolher um pedaço da rede no mapa e tirar croqui, KMZ, Excel e PDF dele.', s: [
  ['p', 'Aperta Ctrl+M', 'No celular é o botão "Croqui e relatórios".', 'entra no modo seleção'],
  ['r', 'Como quer escolher?', '', [['Trecho inteiro', 'Um clique'], ['Do ativo até o fim', 'Clica no ativo: já marca tudo depois dele'], ['De um ponto a outro', 'Clica no começo e no fim']]],
  ['p', 'Marca Leve ou Pesada', 'Para o croqui: Leve é Expedita e Pesada é Convencional.', 'km de cada uma ao vivo'],
  ['r', 'O que quer tirar?', '', [['Croqui', 'No modelo da Energisa'], ['KMZ', 'Abre no Google Earth'], ['Relatório de faixa', 'Excel e PDF'], ['Relatório de manutenção', 'Com inspeções e departamentos'], ['Excel de tudo', 'Trechos, ativos, OS e NAE do pedaço']]]],
  c: ['O relatório usa a mesma classe e as mesmas OS do mapa.']},

xls: {n: 'Excel de qualquer recorte', f: 'O que está filtrado no mapa vira planilha.', s: [
  ['p', 'Pega o recorte', 'O que estiver aberto: estado, regional, polo, município, alimentador, trecho ou seleção.', 'mesmos filtros do mapa'],
  ['p', 'Monta as abas', 'Trechos, ativos, limpeza de faixa, inspeção, manutenção gerada, manutenção executada e NAE.', 'uma aba por assunto'],
  ['p', 'Põe tabela dinâmica', 'Dinâmica de verdade, em azul claro e sem texto sobrando.', 'pronta para filtrar'],
  ['q', 'Passou do limite do Excel?', 'O Excel aceita cerca de um milhão de linhas.', 'mais de 1.048.576 linhas', 'sim', 'Divide em partes']],
  c: ['Os totais da planilha são os mesmos da tela.']},

rank: {n: 'Prioridade da limpeza', f: 'Diz o que limpar primeiro, com a conta aberta. É a camada Prioridade do mapa.', s: [
  ['p', 'Junta o que falhou', 'NAE, DEC e FEC da vegetação nos últimos 12 meses, trecho por trecho.', 'ocorrências da Crítica no trecho'],
  ['p', 'Soma a nota', 'NAE 30%, DEC 30%, FEC 20%, lente de imagem 10% e lente de meio ambiente 10%.', 'nota = soma de peso × valor'],
  ['q', 'Foi limpo nos últimos 12 meses?', 'E a limpeza cobriu pelo menos metade do trecho.', 'limpeza efetiva', 'sim', 'Conta só o que desligou depois da limpeza'],
  ['q', 'É T1 com mais de 3 anos sem limpeza?', 'Ou que nunca foi limpo.', 'T1 com 0,5 km ou mais', 'sim', 'Vai para o topo da lista'],
  ['q', 'Dá NAE toda hora?', 'T1 com NAE em 3 meses diferentes, ou 2 nos últimos 90 dias. Qualquer trecho com NAE em 4 meses.', 'meses com ocorrência', 'sim', 'T1 é no mínimo P1; os outros, no mínimo P2'],
  ['q', 'Foi limpo há pouco tempo?', 'Carência: T1 6 meses, T2 9 e T3 12. Se deu NAE depois da limpeza, continua na fila.', 'cobriu 80% do trecho', 'sim', 'Sai da fila'],
  ['q', 'Já tem OS aberta?', 'Cobrindo 30% ou mais do trecho.', 'OS criada ou pendente', 'sim', 'Sai da fila: já está na carteira'],
  ['r', 'Qual é a faixa?', '', [['P1', 'Nota 3 ou mais'], ['P2', 'De 1,2 a 3'], ['P3', 'De 0,6 a 1,2'], ['P4', 'Abaixo de 0,6']]],
  ['p', 'Ordena', 'Por estado, regional, polo ou alimentador, e por T1, T2 ou T3.', 'do maior para o menor'],
  ['p', 'Deixa mudar os pesos', 'Em Pesos e prazos. A mudança vale só no navegador de quem mudou, e a tela avisa.', 'a soma dos pesos é sempre 100%']],
  c: ['Aqui a faixa (OS_STATUS) e a NAE (Crítica) se encontram. Uma base não muda a outra.', 'Clicar na linha mostra de onde veio cada parte da nota.']},

busca: {n: 'Busca', f: 'Um campo só, no olho do ARGOS, acha qualquer coisa e leva até ela no mapa.', s: [
  ['p', 'Entende o que você digitou', 'Ativo, poste, alimentador, OS, SS, unidade consumidora, município, polo ou coordenada.', 'a partir de 2 ou 3 letras'],
  ['q', 'Tem mais de um resultado?', '', 'parte do código', 'sim', 'Mostra a lista e você escolhe'],
  ['p', 'Mostra o lugar', 'Marca o ponto e abre a ficha. Não dá zoom nem troca de alimentador; Ctrl + Z volta para onde você estava.', 'mesmo mapa, mesmo zoom'],
  ['p', 'Diz onde está', 'Alimentador, trecho e classe.', 'mesma classe do mapa']],
  c: ['Aceita várias OS de uma vez, coladas do Excel.']}
};

// caixas: id: [coluna, linha, nome, o que faz, de quem depende, marca, linhas que ocupa]
const C = {
  gis: [0, 1, 'GIS da rede', 'Vãos, postes, chaves, trafos e subestações', []],
  os: [0, 4, 'OS_STATUS', 'Limpeza de faixa, inspeção e manutenção', []],
  tmb: [0, 3, 'TMAE', 'O tempo de cada atendimento de emergência', []],
  cri: [0, 5, 'Crítica', 'Única base da NAE: os desligamentos', []],
  out: [0, 6, 'Outras bases', 'Queimadas, solicitações do app, SS e clientes por trafo', []],
  rede: [1, 1, 'Rede', 'Liga os vãos do disjuntor até a ponta', ['gis']],
  classe: [1, 2, 'Classe', 'T1, T2, T3 e BT. Único lugar onde é calculada', ['rede'], 'un'],
  trecho: [1, 3, 'Trechos', 'Junta os vãos, com ativo de início e de fim', ['classe']],
  serv: [2, 4, 'OS na rede', 'Do ativo inicial ao final, ou até o fim do ramal, com os km em T1, T2 e T3', ['os', 'trecho']],
  nae: [2, 5, 'NAE na rede', 'Prende cada ocorrência da Crítica ao ativo e ao trecho', ['cri', 'trecho']],
  tma: [2, 6, 'TMAE na rede', 'Prende cada atendimento ao ativo e ao trecho, com o tempo de sair, chegar e consertar', ['tmb', 'trecho']],
  tab: [3, 3, 'Tabela única', 'Uma linha por vão e uma por ativo. Toda tela lê daqui', ['trecho', 'serv', 'nae', 'tma', 'out'], 'un', 2],
  conf: [4, 3, 'Conferência', 'Km, classe, NAE e OS iguais em todo lugar. Não bateu, não publica', ['tab'], 'gate', 2],
  mapa: [5, 1, 'Mapa único', 'Todas as camadas, com os botões T1, T2, T3 e BT', ['conf']], painel: [5, 2, 'Painel do alimentador e do polo', 'Indicadores, faixa, OS, inspeção e NAE', ['conf']],
  sel: [5, 3, 'Ctrl+M e relatórios', 'Seleção, croqui, KMZ, Excel e PDF', ['conf']], xls: [5, 4, 'Excel de qualquer recorte', 'O que está filtrado no mapa vira planilha', ['conf']],
  rank: [5, 5, 'Prioridade da limpeza', 'O que limpar primeiro: P1 a P4, com a conta da nota', ['conf']], busca: [5, 6, 'Busca', 'Ativo, OS, SS, cliente e coordenada', ['conf']]};
const COL = ['Bases, só leitura', 'Rede e classe', 'OS e NAE na rede', 'Uma verdade só', 'Portão', 'Telas'];
const TELAS = ['mapa', 'painel', 'sel', 'xls', 'rank', 'busca'];
