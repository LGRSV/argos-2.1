// Croqui de limpeza de faixa no modelo da Energisa: a janela para conferir, as duas figuras e o Excel pronto.
// Leve é Expedita (13602, célula X26) e Pesada é Convencional (92072, célula X23). Com as duas, o croqui é Convencional e os m² saem só da pesada.
import {metros} from './rede.js?v=12220630';
import {textoOS} from './selecao.js?v=12220630';
import {zip, baixa} from './xlsx.js?v=12220630';
const CL = {leve: '#22d3ee', pesada: '#f97316', resto: '#fff'}, PT = '#0b0e10', GR = Math.PI / 180, nf = (x, c = 0) => x.toLocaleString('pt-BR', {minimumFractionDigits: c, maximumFractionDigits: c}), r3 = x => Math.round(x * 1000) / 1000;
const X = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c])).replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/g, '');
// lugares no modelo, em pontos [x, y, largura, altura]: satélite, esquema e as etiquetas de cima (c) e de baixo (b)
const SAT = [57.75, 61.39, 612.05, 604.88], ESQ = [734.96, 56.34, 573.04, 612.49], ETQ = {c: [139.14, 110.83, 239.61, 86.54], b: [330.75, 557.91, 246.36, 91.48]};
const NADA = 'Nada marcado como Leve ou Pesada: a extensão inteira entrou como Pesada';

// UTM em SIRGAS 2000 (série de Krüger, erro menor que 1 mm). z fixa o fuso: as duas pontas saem no mesmo
export function utm(la, lo, z = Math.floor((lo + 180) / 6) + 1) {
  const f = 1 / 298.257222101, n = f / (2 - f), A = .9996 * 6378137 / (1 + n) * (1 + n * n / 4 + n ** 4 / 64), al = [n / 2 - 2 * n * n / 3 + 5 * n ** 3 / 16, 13 * n * n / 48 - 3 * n ** 3 / 5, 61 * n ** 3 / 240];
  const s = Math.sin(la * GR), d = (lo + 183 - 6 * z) * GR, r = 2 * Math.sqrt(n) / (1 + n), t = Math.sinh(Math.atanh(s) - r * Math.atanh(r * s)), x = Math.atan2(t, Math.cos(d)), h = Math.atanh(Math.sin(d) / Math.hypot(1, t));
  const soma = (a, b, o) => al.reduce((v, q, j) => v + q * a(2 * (j + 1) * x) * b(2 * (j + 1) * h), o); return {e: Math.round(5e5 + A * soma(Math.cos, Math.sinh, h)), n: Math.round(1e7 + A * soma(Math.sin, Math.cosh, x)), z};
}

// no começo do alimentador a rede não tem código nem poste: vale o nome que o trecho dali traz, quase sempre o disjuntor (DJ AL01017017)
function comeco(sel) {
  const p = sel.ini, l = !p.cod && !p.poste && p.d < 1 && sel.linhas.find(l => l.p[0][0] === p.lo && l.p[0][1] === p.la), n = l && sel.trechos.find(t => t.n === l.t)?.ini;
  return /^DJ /.test(n) ? {...p, cod: n, nome: 'disjuntor ' + sel.al} : /^poste /.test(n) ? {...p, poste: n.slice(6), nome: n} : p;
}
// o ponto está a até 15 m de uma linha marcada como um dos tipos que têm km?
const marcado = (sel, p, km = {leve: 1, pesada: 1}) => { const k = Math.cos(p.la * GR); return sel.linhas.some(l => km[l.k] && l.p.some((b, i) => { if (!i) return false; const a = l.p[i - 1], x = (a[0] - p.lo) * k, y = a[1] - p.la, u = (b[0] - a[0]) * k, v = b[1] - a[1], f = Math.max(0, Math.min(1, -(x * u + y * v) / (u * u + v * v || 1))); return Math.hypot(x + f * u, y + f * v) < 14e-5; })); };
// o que vai no croqui: o recorte do mapa com o que a pessoa mudou por cima (q: ini, fim, mun, leve, pesada, os, obra). resto: km escolhidos que ficaram sem marca
function confere(sel, q) {
  const km = k => Math.max(0, r3(q[k] == null ? sel[k] / 1000 : +q[k])) || 0, escrito = k => String(q[k] ?? '').trim(), ponta = (k, p) => q[k] && sel.ativos.find(a => a.cod === q[k]) || p;
  let leve = km('leve'), pesada = km('pesada'); const nada = !leve && !pesada; if (nada) pesada = r3(sel.ext / 1000);
  const resto = !nada && (sel.leve || sel.pesada) ? r3((sel.ext - (leve && sel.leve) - (pesada && sel.pesada)) / 1000) : 0;
  const ini = ponta('ini', comeco(sel)), fim = ponta('fim', sel.fim), mun = escrito('mun') || sel.mun[0] || '', ramal = !fim.cod && !resto && sel.trechos.length === 1 && !sel.trechos[0].parte;
  let texto = textoOS({...sel, ini, fim, trechos: ramal ? sel.trechos : [], mun: [mun], leve: leve * 1000, pesada: pesada * 1000}); if (leve && pesada) texto = texto.replace('km/MT', `km/MT (${nf(leve, 3)} km leve/expedita + ${nf(pesada, 3)} km pesada/convencional)`);
  const fora = resto ? [['inicial', ini], ['final', fim]].filter(([, p]) => !marcado(sel, p, {leve, pesada})).map(x => x[0]) : [], aviso = nada ? NADA : fora.length ? `A chave ${fora.join(' e a ')} ${fora.length > 1 ? 'ficam' : 'fica'} fora do que foi marcado como Leve ou Pesada: confira` : '';
  return {ini, fim, mun, leve, pesada, resto, nada, aviso, texto, os: escrito('os'), obra: escrito('obra'), nIni: ini.cod || ini.nome, nFim: fim.cod || (ramal ? 'FIM DE LINHA' + (fim.poste ? ` (POSTE ${fim.poste})` : '') : fim.nome)};
}
// km de carro da base do polo até o começo; sem rota, linha reta x 1,35
async function desloca(p, mun, polo) {
  const {BASES} = await import('./polo-rota.js?v=12220630'), b = Object.values(BASES).find(b => b.mun.includes(mun)) || BASES[polo];
  try { const r = await fetch(`https://router.project-osrm.org/route/v1/driving/${b.lo},${b.la};${p.lo},${p.la}?overview=false`, {signal: AbortSignal.timeout(8000)}).then(r => r.json()); return {km: Math.round(r.routes[0].distance / 1000)}; }
  catch { return {km: Math.round(metros([b.la, b.lo], [p.la, p.lo]) * 1.35 / 1000), estimado: true}; }
}

// ---------------------------------------------------------------- figuras
const TILE = 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/', mx = lo => (lo + 180) / 360 * 256, my = la => 128 - 128 / Math.PI * Math.atanh(Math.sin(la * GR));
// enquadra o escolhido com folga para as etiquetas: zoom, canto, metros por ponto e a conta de [lon, lat] para a figura.
// Para no zoom 18, para sobrar vizinhança; um vão curto vai até o 20, para a linha não sumir debaixo dos pinos
function enquadra([a0, o0, a1, o1], W, H, [lado, cima, baixo]) {
  const x0 = mx(o0), y0 = my(a1), dx = mx(o1) - x0, dy = my(a0) - y0, z = Math.min(Math.max(18, Math.min(20, Math.log2(150 / (Math.max(dx, dy) || 1e-9)))), Math.log2(Math.min(W * (1 - 2 * lado) / (dx || 1e-9), H * (1 - cima - baixo) / (dy || 1e-9)))), k = 2 ** z, ox = (x0 + dx / 2) * k - W / 2, oy = (y0 + dy / 2) * k - H * (1 + cima - baixo) / 2;
  return {z, ox, oy, mpp: 156543.03392 * Math.cos((a0 + a1) / 2 * GR) / k, p: (lo, la) => [mx(lo) * k - ox, my(la) * k - oy]};
}
// fotos do satélite que cobrem a figura. Onde não há foto neste zoom, vale o pedaço da foto do zoom de cima (até 6 acima)
async function fotos({z, ox, oy}, W, H) {
  const zt = Math.min(19, Math.ceil(z)), T = 256 * 2 ** (z - zt), L = [];
  const uma = async (i, j) => { for (let s = 0; s <= 6; s++) { const f = 2 ** s, l = 256 / f, im = new Image(); im.crossOrigin = 'anonymous'; im.src = `${TILE}${zt - s}/${j >> s}/${i >> s}?blankTile=false`; if (await im.decode().then(() => true, () => false)) return [im, i % f * l, j % f * l, l, l, i * T - ox, j * T - oy, T + .5, T + .5]; } throw 0; };
  for (let i = Math.floor(ox / T); i * T < ox + W; i++) for (let j = Math.floor(oy / T); j * T < oy + H; j++) L.push(uma(i, j));
  return Promise.race([Promise.all(L), new Promise((_, e) => setTimeout(e, 20000))]);
}
// letreiros que não se cobrem: cada um fica no primeiro lado livre do seu ponto. cheio: caixas ocupadas; fio: a linha escolhida, coberta só se não houver outro jeito
const rastro = (a, b, r) => { const n = Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / (2 * r)) || 1; return Array.from({length: n + 1}, (_, i) => [0, 1].map(k => a[k] + (b[k] - a[k]) * i / n)).map(([x, y]) => [x - r, y - r, x + r, y + r]); };
const cobre = (q, L) => L.reduce((s, o) => s + Math.max(0, Math.min(q[2], o[2]) - Math.max(q[0], o[0])) * Math.max(0, Math.min(q[3], o[3]) - Math.max(q[1], o[1])), 0);
// lados: [quanto do letreiro fica à esquerda do ponto (0 a 1), afastamento em x, em y]
const L_PINO = [[.5, 0, -66], [0, 24, -32], [1, -24, -32], [.2, 0, -66], [.8, 0, -66], [0, 0, -66], [1, 0, -66], [0, 24, -4], [1, -24, -4], [.5, 0, 26], [0, 0, 26], [1, 0, 26], [.5, 0, -110], [0, 0, -110], [1, 0, -110]];
const L_CHAVE = [[.5, 0, -18], [.5, 0, 18], [0, 12, 0], [1, -12, 0], [0, 10, -17], [1, -10, -17], [0, 10, 17], [1, -10, 17], [.2, 0, -18], [.8, 0, -18], [.2, 0, 18], [.8, 0, 18], [0, 14, -28], [1, -14, -28], [0, 14, 28], [1, -14, 28]];
function letreiros(g, W, H, fio) {
  const cheio = [], mede = (t, tam) => { g.font = `600 ${tam}px Arial, sans-serif`; g.textBaseline = 'middle'; return g.measureText(t).width; };
  const escreve = (t, x, y, tam) => { mede(t, tam); g.lineWidth = tam / 4.5; g.strokeStyle = PT; g.strokeText(t, x, y); g.fillStyle = '#fff'; g.fillText(t, x, y); };
  // sempre: sem lado livre, vai no que cobre menos; senão, fica sem letreiro
  const nota = (t, [x, y], tam, lados, sempre) => {
    const w = mede(t, tam), m = tam * .62, L = lados.map(([f, a, b]) => { const u = Math.max(6, Math.min(W - w - 16, x - w * f + a - 5)); return [u, y + b - m, u + w + 10, y + b + m]; }).filter(q => q[1] > 6 && q[3] < H - 6);
    let q, n = Infinity; for (const o of L) { const k = cobre(o, cheio) * 10 + cobre(o, fio); if (k < n) { q = o; n = k; } if (!k) break; }
    if (q && (!n || sempre)) { cheio.push(q); escreve(t, q[0] + 5, (q[1] + q[3]) / 2, tam); }
  };
  return {cheio, mede, escreve, nota};
}
// o resto do alimentador em cinza, o escolhido sem marca em branco, Leve e Pesada nas cores do mapa. Sem marca nenhuma no mapa, vale o tipo do croqui
function rede(g, q, sel, c, sat) {
  const risca = (L, cor, w) => { g.beginPath(); for (const l of L) l.p.forEach((a, i) => g[i ? 'lineTo' : 'moveTo'](...q.p(...a))); g.strokeStyle = cor; g.lineWidth = w; g.stroke(); };
  const tem = !c.nada && sel.linhas.some(l => l.k), so = c.leve && c.pesada ? '' : c.leve ? 'leve' : 'pesada', de = t => sel.linhas.filter(l => { const k = tem ? l.k : so; return (c[k] ? k : '') === t; }), sem = de(''), leve = de('leve'), pesada = de('pesada');
  g.lineCap = g.lineJoin = 'round'; if (sat) { risca(sel.fundo, PT + '99', 5); risca(sem, PT + '99', 8); }
  risca(sel.fundo, sat ? '#c3cbd0' : '#6b767d', 2.5); risca(sem, '#fff', 4.5); if (sat) risca([...leve, ...pesada], '#fff', 11); risca(leve, CL.leve, 7); risca(pesada, CL.pesada, 7);
}
const NOME = {leve: 'Leve', pesada: 'Pesada', resto: 'Fora da limpeza'}, itens = c => Object.keys(NOME).filter(t => c[t]);
function legenda(g, T, c, W, tam) {
  const L = itens(c).map(t => [CL[t], `${NOME[t]} ${nf(c[t], 3)} km`]), w = Math.max(...L.map(l => T.mede(l[1], tam))) + 92, x = W - w - 20, h = 18 + 42 * L.length;
  g.fillStyle = PT + 'e0'; g.beginPath(); g.roundRect(x, 20, w, h, 10); g.fill(); L.forEach(([cor, t], i) => { const y = 50 + 42 * i; g.fillStyle = cor; g.fillRect(x + 16, y - 6, 46, 11); T.escreve(t, x + 76, y, tam); }); T.cheio.push([x, 20, W, 20 + h]);
}
function escala(g, T, mpp, W, H, tam) {
  const alvo = mpp * W * .24, o = 10 ** Math.floor(Math.log10(alvo)), m = [5, 2, 1].find(v => v * o <= alvo) * o, w = m / mpp;
  g.fillStyle = PT; g.fillRect(22, H - 38, w + 6, 13); g.fillStyle = '#fff'; g.fillRect(25, H - 35, w, 7); T.escreve(m < 1000 ? m + ' m' : m / 1000 + ' km', 25, H - 60, tam); T.cheio.push([16, H - 80, 32 + w, H]);
}
function pino(g, T, [x, y]) {
  g.fillStyle = '#facc15'; g.strokeStyle = PT; g.lineWidth = 2.5; g.beginPath(); g.arc(x, y - 30, 13, Math.PI * .85, Math.PI * 2.15); g.lineTo(x, y); g.closePath(); g.fill(); g.stroke(); g.fillStyle = PT; g.beginPath(); g.arc(x, y - 30, 4.5, 0, 7); g.fill(); T.cheio.push([x - 15, y - 46, x + 15, y + 4]);
}
// B: SAT ou ESQ; tela: largura, quando é só para ver na janela. Devolve {cv, pi, pf, ok}: a figura, onde caíram o início e o fim e se o satélite carregou
async function figura(sel, c, B, tela) {
  const sat = B === SAT, W = tela || (sat ? 1100 : 900), H = Math.round(W * B[3] / B[2]), tam = sat ? 28 : 24, cv = Object.assign(document.createElement('canvas'), {width: W, height: H}), g = cv.getContext('2d'), n = itens(c).length, q = enquadra(sel.bb, W, H, sat && !tela ? [.12, .31, .24] : [.1, (100 + 42 * n) / H, .15]), pi = q.p(c.ini.lo, c.ini.la), pf = q.p(c.fim.lo, c.fim.la);
  let ok = true; g.fillStyle = sat ? '#dfe4de' : PT; g.fillRect(0, 0, W, H); if (sat) try { for (const a of await fotos(q, W, H)) g.drawImage(...a); } catch { ok = false; }
  rede(g, q, sel, c, sat); const T = letreiros(g, W, H, sel.linhas.flatMap(l => l.p.slice(1).flatMap((a, i) => rastro(q.p(...l.p[i]), q.p(...a), 5))));
  // no satélite do Excel, guarda o lugar das duas etiquetas e das linhas delas até os pinos
  if (sat && !tela) { const [ec, eb] = [ETQ.c, ETQ.b].map(e => [e[0] - B[0], e[1] - B[1], e[0] - B[0] + e[2], e[1] - B[1] + e[3]].map(v => v / B[2] * W)), [alto, fundo] = pi[1] <= pf[1] ? [pi, pf] : [pf, pi]; T.cheio.push(ec, eb, ...rastro([(ec[0] + ec[2]) / 2, ec[3]], alto, 4), ...rastro([(eb[0] + eb[2]) / 2, eb[1]], fundo, 4)); }
  // no esquema, as chaves do pedaço, com o código onde couber (as 120 mais importantes, religador primeiro)
  const ordem = a => 'RL RO IS CT CF FR FU'.indexOf(a.tipo), chaves = sat ? [] : sel.ativos.filter(a => a.tipo !== 'TR').sort((a, b) => ordem(a) - ordem(b)).slice(0, 120).map(a => [a.cod, q.p(a.lo, a.la)]);
  for (const [, [x, y]] of chaves) { g.fillStyle = '#fff'; g.fillRect(x - 5, y - 5, 10, 10); g.fillStyle = PT; g.fillRect(x - 2.5, y - 2.5, 5, 5); T.cheio.push([x - 6, y - 6, x + 6, y + 6]); }
  legenda(g, T, c, W, tam); escala(g, T, q.mpp, W, H, tam); pino(g, T, pi); pino(g, T, pf);
  T.nota(`Início ${c.ini.cod || c.ini.nome}`, pi, tam, L_PINO, true); T.nota(`Fim ${c.fim.cod || c.fim.nome}`, pf, tam, L_PINO, true); for (const [t, p] of chaves) if (t !== c.ini.cod && t !== c.fim.cod) T.nota(t, p, 16, L_CHAVE);
  return {cv, pi, pf, ok};
}

// ---------------------------------------------------------------- Excel
// a descrição como fórmula do Excel, com as células no lugar dos valores: quem mudar a célula muda a descrição. O parêntese só aparece com os dois tipos
const REFS = [[/(?<=aproximadamente )[\d.,]+/, 'ROUND(U11,IF(U11<10,2,1))'], [/(?<=km\/MT)( \(.*?\))?/, 'IF(AND(X26>0,X23>0)," ("&FIXED(X26,3,TRUE)&" km leve/expedita + "&FIXED(X23,3,TRUE)&" km pesada/convencional)","")'], [/(?<=Chave inicial )(?!conforme).+?(?= até )/, 'U3'], [/(?<=até a chave )[^,]+|(?<=até o )poste [^,]+/, 'U6'], [/(?<=no alimentador )[^,]+/, 'U9']];
const formula = t => REFS.reduce((f, [de, ref]) => f.replace(de, () => `"&${ref}&"`), `"${t.replace(/"/g, '""')}"`);
// campos (todos opcionais): ini e fim (código de um ativo do pedaço), mun, leve e pesada em km, desloc em km, os, obra
export async function montaCroqui(sel, campos = {}) {
  const c = confere(sel, campos), avisos = c.aviso ? [c.aviso] : [], conv = c.pesada > 0, km = r3(c.leve + c.pesada); let d = campos.desloc;
  if (d == null || d === '') { const r = await desloca(c.ini, c.mun, sel.polo); d = r.km; if (r.estimado) avisos.push(`A rota de carro não respondeu: o deslocamento de ${d} km é estimativa, em linha reta x 1,35`); } d = Math.max(0, +d) || 0;
  const [{default: modelo}, s, e] = await Promise.all([import('./croqui-modelo.js?v=12220630'), figura(sel, c, SAT), figura(sel, c, ESQ)]); if (!s.ok) avisos.push('A foto de satélite não carregou: a figura foi sem ela');
  const a = utm(c.ini.la, c.ini.lo), b = utm(c.fim.la, c.fim.lo, a.z), Y2 = `ATIVO INICIAL: ${c.nIni}\nLONGITUDE:  ${a.e}\nLATITUDE: ${a.n}`, Y3 = `ATIVO FINAL: ${c.nFim}\nLONGITUDE:  ${b.e}\nLATITUDE: ${b.n}`;
  // etiquetas do satélite: a ponta mais alta na figura fica na caixa de cima, para as linhas não se cruzarem. mira: onde a linha acaba, em partes da caixa
  const E = [[s.pi, '$Y$2', Y2], [s.pf, '$Y$3', Y3]]; if (s.pi[1] > s.pf[1]) E.reverse(); const [[pc, cRef, cTxt], [pb, bRef, bTxt]] = E;
  const mira = (p, [x, y, w, h]) => [(SAT[0] + p[0] / s.cv.width * SAT[2] - x) / w, (SAT[1] + p[1] / s.cv.height * SAT[3] - y) / h].map(v => Math.round(v * 1e5)), [cx, cy] = mira(pc, ETQ.c), [bx, by] = mira(pb, ETQ.b);
  const v = {
    ini: c.nIni, iniE: a.e, iniN: a.n, fim: c.nFim, fimE: b.e, fimN: b.n, fuso: a.z + 'S', al: sel.al, os: c.os, obra: c.obra, tipo: conv ? 'Convencional' : 'Expedita', km, leve: c.leve, pesada: c.pesada, mista: conv ? c.leve : 0, desloc: d, volta: r3(d + km), total: r3(2 * (d + km)),
    T17: conv ? 'LIMPEZA (M²) PREVISTO 25501' : 'LIMPEZA EXPEDITA (M) 13602', U17: conv ? 'ABERTURA (M²) PREVISTO 25502' : '', T18: Math.round(conv ? c.pesada * 15000 * .8 : c.leve * 1000), U18: conv ? Math.round(c.pesada * 15000 * .2) : '', y23: +(c.pesada * .015).toPrecision(12), y26: Math.round(c.leve * 10000),
    Y2, Y3, cRef, cTxt, cx, cy, bRef, bTxt, bx, by, L41: `OS: ${c.os}\nChave Referência: ${c.nIni}\nAlimentador: ${sel.al}\nObra: ${c.obra}`, texto: c.texto,
    formula: formula(c.texto)};
  const arqs = modelo.map(([n, t, b64]) => [n, b64 ? Uint8Array.from(atob(t), q => q.charCodeAt(0)) : t.replace(/\{\{(\w+)\}\}/g, (_, k) => X(v[k]))]), img = async (cv, t) => new Uint8Array(await (await new Promise(r => cv.toBlob(r, t, .9))).arrayBuffer());
  arqs.push(['xl/media/image1.jpeg', await img(s.cv, 'image/jpeg')], ['xl/media/image4.png', await img(e.cv, 'image/png')]); const arq = t => t.replace(/[^\w.-]+/g, '_'), ch = arq(c.nIni);
  return {blob: new Blob([await zip(arqs)], {type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}), nome: `CROQUI_CH_${ch}${ch.includes(sel.al) ? '' : '_' + arq(sel.al)}.xlsx`, avisos};
}

// ---------------------------------------------------------------- janela
const CSS = `.cq{width:min(940px,calc(100vw - 20px));max-width:none;max-height:calc(100dvh - 20px);padding:0;overflow:auto;overscroll-behavior:contain;scrollbar-width:thin;color-scheme:dark;border:1px solid var(--vb);border-radius:14px;background:#12171a;color:var(--fg);font:15px/1.4 var(--f)}.cq::backdrop{background:rgb(0 0 0/.62)}
.cq form{display:grid;grid-template-columns:minmax(0,11fr) minmax(0,12fr);gap:14px 20px;padding:0 20px}.cq header,.cq .tx,.cq .st,.cq footer{grid-column:1/-1}.cq p{margin:0}
.cq header{position:sticky;top:0;z-index:1;display:flex;flex-wrap:wrap;align-items:baseline;gap:2px 12px;padding:16px 44px 12px 0;background:#12171a;border-bottom:1px solid var(--ln)}.cq h2{margin:0;font:700 23px/1.1 var(--fc)}.cq header span{color:var(--mu)}.cq header button{position:absolute;right:-12px;top:6px;width:44px;height:44px;font-size:24px;border-radius:9px}.cq header button:hover{background:rgb(255 255 255/.12)}
.cq .fg{aspect-ratio:1.012;border-radius:10px;overflow:hidden;background:#0b0e10}.cq .fg:empty{display:grid;place-items:center;color:var(--mu)}.cq .fg:empty:before{content:"Carregando a imagem"}.cq canvas{display:block;width:100%}.cq .cp{display:grid;grid-template-columns:1fr 1fr;gap:12px;align-content:space-between}.cq label{display:grid;gap:4px;color:var(--mu)}.cq .l{grid-column:1/-1}
.cq input,.cq select{width:100%;min-width:0;min-height:46px;font:500 16px var(--f);color:var(--fg);background:#0c0f11;border:1px solid #58636b;border-radius:9px;padding:0 12px}.cq .tx{font-size:16px}.cq .st{color:var(--ac);font-weight:600}.cq .st:empty{display:none}
.cq footer{position:sticky;bottom:0;display:flex;justify-content:flex-end;gap:10px;padding:12px 0 16px;background:#12171a}.cq footer button{min-height:46px;padding:0 20px;border:1px solid var(--ln);border-radius:10px;font-weight:600;background:#1a2024}.cq footer button:hover{border-color:var(--ac)}.cq footer .p{background:var(--ac);border-color:var(--ac);color:#14181b;font-weight:700}.cq footer .p:hover{filter:brightness(1.12)}.cq button:disabled{opacity:.55;cursor:progress}
@media(max-width:720px){.cq form{grid-template-columns:minmax(0,1fr);padding:0 14px}}`;
export async function abreCroqui(sel, {avisa = () => {}, entre = null} = {}) {
  const inteiro = sel;
  if (document.querySelector('dialog.cq')) return;                     // dois cliques seguidos abrem uma janela só
  const dlg = document.createElement('dialog'), nada = !sel.leve && !sel.pesada, tudo = nada || sel.ext - sel.leve - sel.pesada < 1, km = m => r3(m / 1000).toFixed(3), maiuscula = s => s[0].toUpperCase() + s.slice(1);
  // na lista, primeiro a ponta do recorte e depois os ativos do pedaço, do mais perto dela ao mais longe (com parte sem marca, antes os do que foi marcado)
  const lista = p => `<option value="">${X(maiuscula(p.nome))}</option>` + sel.ativos.filter(a => a.cod !== p.cod).map(a => [metros([a.la, a.lo], [p.la, p.lo]) + (tudo || marcado(sel, a) ? 0 : 1e6), a]).sort((a, b) => a[0] - b[0]).map(([, a]) => `<option value="${X(a.cod)}">${X(`${a.nome} ${a.cod}, ${a.t}`)}</option>`).join('');
  dlg.className = 'cq'; dlg.setAttribute('aria-label', 'Croqui de limpeza de faixa');
  dlg.innerHTML = `<style>${CSS}</style><form><header><h2>Croqui de limpeza de faixa</h2><span>${X(sel.al)} · ${X(sel.se)}</span><button type="button" data-x aria-label="Fechar">×</button></header><div class="fg"></div><div class="cp">
    <label class="l">Chave inicial<select name="ini" autofocus>${lista(comeco(sel))}</select></label><label class="l">Chave final<select name="fim">${lista(sel.fim)}</select></label>
    <label>Leve (km)<input name="leve" type="number" min="0" step="0.001" value="${km(sel.leve)}"></label><label>Pesada (km)<input name="pesada" type="number" min="0" step="0.001" value="${km(nada ? sel.ext : sel.pesada)}"></label>
    <label>Município<input name="mun" list="cqm" required maxlength="80" autocomplete="off" value="${X(sel.mun[0] || '')}"><datalist id="cqm">${sel.mun.map(m => `<option value="${X(m)}">`).join('')}</datalist></label><label><span class="ds"></span><input name="desloc" type="number" min="0" step="any"></label>
    <label>OS<input name="os" maxlength="30" autocomplete="off"></label><label>Obra<input name="obra" maxlength="30" autocomplete="off"></label></div>
    <p class="tx"></p><p class="st" role="status"></p><footer><button type="button" data-x>Cancelar</button><button class="p">Baixar croqui</button></footer></form>`;
  const f = dlg.querySelector('form'), $ = s => dlg.querySelector(s), campos = () => Object.fromEntries(new FormData(f)), agora = () => confere(sel, campos()); let mao = false, figs = 0, rotas = 0;
  const texto = () => { const c = agora(); $('.tx').textContent = c.texto; const r = nada && !c.leve && c.pesada === r3(sel.ext / 1000) ? NADA : c.aviso; $('.st').textContent = r && r + '.'; }, rotulo = est => { $('.ds').textContent = est ? 'Deslocamento estimado (km)' : 'Deslocamento (km)'; };
  // só vale a última figura e a última rota pedidas; deslocamento digitado não é trocado pelo da rota. 28 / 15: a letra de 28 da figura aparece com 15 na janela
  const desenha = async () => { const n = ++figs, r = await figura(sel, agora(), SAT, Math.round($('.fg').clientWidth * 28 / 15)); if (n === figs) $('.fg').replaceChildren(r.cv); };
  const rota = async () => { if (mao) return; const n = ++rotas, c = agora(); f.desloc.value = ''; f.desloc.placeholder = 'Calculando'; rotulo(); const r = await desloca(c.ini, c.mun, sel.polo).catch(() => ({km: ''})); if (n !== rotas) return; f.desloc.placeholder = ''; if (!mao) { f.desloc.value = r.km; rotulo(r.estimado); } };
  f.oninput = e => { if (e.target.name === 'desloc') { mao = e.target.value !== ''; rotulo(); } texto(); };
  f.onchange = e => { const k = e.target.name; if (entre && ['ini', 'fim'].includes(k)) { const n = f.ini.value || f.fim.value ? entre(f.ini.value, f.fim.value) : inteiro; if (n) { sel = n; f.leve.value = km(sel.leve); f.pesada.value = km(!sel.leve && !sel.pesada ? sel.ext : sel.pesada); f.mun.value = sel.mun[0] || ''; } else avisa('Estas duas chaves não estão no mesmo caminho: os km não mudaram', 6000); texto(); } if (['ini', 'fim', 'leve', 'pesada'].includes(k)) desenha(); if (['ini', 'mun', 'desloc'].includes(k)) rota(); };
  f.onsubmit = async e => {
    e.preventDefault(); const b = $('.p'); b.disabled = true; $('.st').textContent = 'Montando o croqui';
    try { const r = await montaCroqui(sel, campos()); if (!dlg.open) return; baixa(r.blob, r.nome); dlg.close(); avisa([`Croqui pronto: ${r.nome}`, ...r.avisos].join('. '), 8000); }
    catch (err) { console.warn(err); b.disabled = false; $('.st').textContent = 'Não consegui montar o croqui. Confira a internet e tente de novo.'; }
  };
  dlg.onclick = e => { if (e.target.closest('[data-x]')) dlg.close(); }; dlg.onclose = () => dlg.remove(); document.body.append(dlg); dlg.showModal(); texto(); rota(); await desenha();
}
