// Etiquetas e símbolos do mapa, desenhados na hora no estilo da Clássica. O nome da imagem diz o que desenhar: "M|cor|quantidade".
export const COR = {1: '#3b82f6', 2: '#22c55e', 3: '#facc15', 0: '#fb923c'}, ANO = {2022: '#6d28d9', 2023: '#22d3ee', 2024: '#4ade80', 2025: '#facc15', 2026: '#fb923c', 2027: '#f87171', 2028: '#f472b6'};
const Q = 2, C = '"IBM Plex Sans Condensed","Arial Narrow",sans-serif', M = '"IBM Plex Mono",Consolas,monospace', S = '"IBM Plex Sans",system-ui,sans-serif', PT = '#0b0e10';
const regua = document.createElement('canvas').getContext('2d'), larg = (t, f) => (regua.font = f, regua.measureText(t).width);
function tela(w, h, f) { const c = document.createElement('canvas'); c.width = Math.ceil(w * Q); c.height = Math.ceil(h * Q); const x = c.getContext('2d'); x.scale(Q, Q); x.textBaseline = 'middle'; x.lineJoin = 'round'; f(x); return x.getImageData(0, 0, c.width, c.height); }
const caixa = (x, a, b, w, h, r, cor, borda, e = 2) => { x.beginPath(); x.roundRect(a, b, w, h, r); x.fillStyle = cor; x.fill(); if (borda) { x.strokeStyle = borda; x.lineWidth = e; x.stroke(); } };
const texto = (x, t, a, b, f, cor, al = 'left') => { x.font = f; x.fillStyle = cor; x.textAlign = al; x.fillText(t, a, b); };
const curto = n => +n >= 1e4 ? Math.round(n / 1e3) + ' mil' : (+n).toLocaleString('pt-BR');
const losango = (x, a, b, r, cor, e) => { x.save(); x.shadowColor = '#000c'; x.shadowBlur = 3; x.shadowOffsetY = 2; x.beginPath(); x.moveTo(a, b - r); x.lineTo(a + r, b); x.lineTo(a, b + r); x.lineTo(a - r, b); x.closePath(); x.fillStyle = cor; x.fill(); x.restore(); x.strokeStyle = '#fff'; x.lineWidth = e; x.stroke(); };
function selo(x, n, a, b) { const t = curto(n), f = `700 12px ${M}`, w = Math.max(18, larg(t, f) + 9); caixa(x, a, b, w, 18, 9, PT, '#fff', 1.6); texto(x, t, a + w / 2, b + 9.6, f, '#fff', 'center'); return w; }
const tam = n => Math.max(18, larg(curto(n), `700 12px ${M}`) + 9);
const contorno = (t, f, cor, h, e = 3.6) => { const w = larg(t, f) + 8; return tela(w, h, x => { x.font = f; x.strokeStyle = PT; x.lineWidth = e; x.strokeText(t, 4, h / 2); x.fillStyle = cor; x.fillText(t, 4, h / 2); }); };
const claro = c => ['#c81e1e', '#ef4444'].includes(c) ? '#fff' : PT;      // letra que se lê em cima da cor
const D = {
  T: (c, nome, n, cor = '#c81e1e') => { const f = `700 14.5px ${C}`, w = larg(nome, f), r = n ? Math.max(18, larg(curto(n), `700 12px ${M}`) + 9) : 0, W = 4 + 6 + w + 6 + (r ? r + 4 : 0); return tela(W, 24, x => { caixa(x, 0, 0, W, 24, 4, '#0b0e10d9'); x.fillStyle = COR[c]; x.fillRect(0, 0, 4, 24); texto(x, nome, 10, 12.8, f, '#fff'); if (r) { caixa(x, W - r - 3, 3, r, 18, 9, cor); texto(x, curto(n), W - r / 2 - 3, 12.8, `700 12px ${M}`, claro(cor), 'center'); } }); },
  O: (ano, chip, data, km) => { const f1 = `700 14px ${C}`, f2 = `600 14px ${M}`, f3 = `600 12px ${S}`, a = larg(chip, f1) + 12, b = larg(data, f2), k = larg(km, f3), W = 5 + a + 7 + b + 7 + k + 8, t = +ano === 2022 ? '#fff' : PT; return tela(W, 27, x => { caixa(x, 1.3, 1.3, W - 2.6, 24.4, 5, ANO[ano] || '#aaa', PT, 2.4); caixa(x, 5, 4.5, a, 18, 4, PT); texto(x, chip, 11, 14, f1, '#fff'); texto(x, data, a + 12, 14, f2, t); texto(x, km, a + b + 19, 14, f3, t); }); },
  M: (cor, n) => +n > 1 ? (m => tela(m * 2, 46, x => { losango(x, m, 27, 12.5, cor, 2.6); selo(x, n, m + 3, 1); }))(tam(n) + 5) : tela(30, 30, x => losango(x, 15, 14, 11.5, cor, 2.4)),
  m: cor => tela(18, 18, x => losango(x, 9, 8.6, 6.8, cor, 1.6)),
  G: (cor, n) => tela(+n > 1 ? tam(n) * 2 + 16 : 30, 46, x => { const a = +n > 1 ? tam(n) + 8 : 15; x.save(); x.shadowColor = '#000c'; x.shadowBlur = 3; x.beginPath(); x.moveTo(a, 42); x.bezierCurveTo(a - 5, 34, a - 11, 30, a - 11, 22); x.arc(a, 22, 11, Math.PI, 0); x.bezierCurveTo(a + 11, 30, a + 5, 34, a, 42); x.closePath(); x.fillStyle = cor; x.fill(); x.restore(); x.strokeStyle = '#fff'; x.lineWidth = 2.4; x.stroke(); x.fillStyle = PT; x.beginPath(); x.arc(a, 22, 4, 0, 7); x.fill(); if (+n > 1) selo(x, n, a + 5, 1); }),
  g: cor => tela(16, 22, x => { x.beginPath(); x.moveTo(8, 21); x.bezierCurveTo(6, 16, 2, 14, 2, 8.5); x.arc(8, 8.5, 6, Math.PI, 0); x.bezierCurveTo(14, 14, 10, 16, 8, 21); x.closePath(); x.fillStyle = cor; x.fill(); x.strokeStyle = '#fff'; x.lineWidth = 1.5; x.stroke(); }),
  N: n => { const t = curto(n), f = `700 13px ${M}`, w = Math.max(24, larg(t, f) + 13); return tela(w + 3, 27, x => { caixa(x, 1.5, 1.5, w, 24, 12, '#c81e1e', '#fff', 1.8); texto(x, t, w / 2 + 1.5, 14, f, '#fff', 'center'); }); },
  B: (cor, n) => { const f = `700 13px ${M}`, w = Math.max(26, larg(n, f) + 14); return tela(w + 4, 35, x => { x.save(); x.shadowColor = '#000c'; x.shadowBlur = 3; x.beginPath(); x.moveTo(w / 2 - 5, 25); x.lineTo(w / 2 + 2, 34); x.lineTo(w / 2 + 9, 25); x.closePath(); x.fillStyle = cor; x.fill(); caixa(x, 2, 2, w, 24, 12, cor); x.restore(); x.strokeStyle = PT; x.lineWidth = 2; x.beginPath(); x.roundRect(2, 2, w, 24, 12); x.stroke(); texto(x, n, w / 2 + 2, 14.6, f, PT, 'center'); }); },
  H: (cor, n) => { const t = curto(n), f = `700 13px ${M}`, w = Math.max(24, larg(t, f) + 13); return tela(w + 3, 27, x => { caixa(x, 1.5, 1.5, w, 24, 12, cor, PT, 2); texto(x, t, w / 2 + 1.5, 14, f, claro(cor), 'center'); }); },
  h: cor => tela(11, 11, x => { x.beginPath(); x.arc(5.5, 5.5, 4, 0, 7); x.fillStyle = cor; x.fill(); x.strokeStyle = PT; x.lineWidth = 1.3; x.stroke(); }),
  n: () => tela(10, 10, x => { x.beginPath(); x.arc(5, 5, 3.8, 0, 7); x.fillStyle = '#ef4444'; x.fill(); x.strokeStyle = '#fff'; x.lineWidth = 1.2; x.stroke(); }),
  Q: cor => tela(18, 18, x => caixa(x, 2, 2, 14, 14, 3, cor, '#fff', 2)),
  P: () => tela(16, 16, x => { x.beginPath(); x.arc(8, 8, 5.8, 0, 7); x.fillStyle = '#dc2626'; x.fill(); x.strokeStyle = '#fff'; x.lineWidth = 2.4; x.stroke(); }),
  F: () => tela(34, 34, x => { x.beginPath(); x.arc(17, 17, 14.5, 0, 7); x.fillStyle = '#ea580c'; x.fill(); x.strokeStyle = '#fff'; x.lineWidth = 2.4; x.stroke(); x.beginPath(); x.moveTo(17, 6.5); x.bezierCurveTo(18.5, 12, 25, 14, 24, 21); x.bezierCurveTo(23.4, 25.6, 20, 27.5, 17, 27.5); x.bezierCurveTo(13, 27.5, 10, 24.6, 10, 20.6); x.bezierCurveTo(10, 17, 12.4, 15.4, 13, 13); x.bezierCurveTo(14.4, 14, 15, 15.2, 15, 16.4); x.bezierCurveTo(16.8, 13.8, 17.4, 10, 17, 6.5); x.fillStyle = '#fff'; x.fill(); }),
  f: () => tela(12, 12, x => { x.beginPath(); x.arc(6, 6, 4.4, 0, 7); x.fillStyle = '#ffd54a'; x.fill(); x.strokeStyle = '#2b0a00'; x.lineWidth = 1.6; x.stroke(); }),
  C: nome => contorno(nome.toUpperCase().split('').join('\u200a'), `700 13px ${C}`, '#f3f4f4', 20), S: nome => contorno(nome, `600 13.5px ${S}`, '#fff', 20), A: cod => contorno(cod, `600 12.5px ${M}`, '#fff', 18),
};
// símbolos fixos dos ativos: quadrado = chave, triângulo = trafo
const quad = (cor, t, tc = '#fff', borda = '#fff', w = 24) => tela(w, 20, x => { caixa(x, 1.5, 1.5, w - 3, 17, 4, cor, borda); texto(x, t, w / 2, 10.8, `700 11px ${S}`, tc, 'center'); });
const tri = cor => tela(20, 19, x => { x.fillStyle = cor; x.strokeStyle = '#fff'; x.lineWidth = 1.8; x.beginPath(); x.moveTo(10, 2); x.lineTo(18.4, 17); x.lineTo(1.6, 17); x.closePath(); x.fill(); x.stroke(); });
export function liga(map) {
  const po = (n, i) => map.addImage(n, i, {pixelRatio: Q});
  po('SE', quad('#fff', 'SE', '#111', '#111', 26)); po('DJ', quad('#fff', 'DJ', '#111', '#111', 26)); po('RL', quad('#1e3a8a', '79', '#fff', '#fff', 26)); po('RO', quad('#7c2d12', 'RL', '#fff', '#fff', 26)); po('TR', tri('#16a34a')); po('TRp', tri('#3b82f6'));
  for (const k of ['FU', 'FR', 'CF', 'CT', 'IS', 'Un']) po(k, quad('#7fe7ff', k, '#08262e', PT)); for (const k of ['RG', 'BC', 'RT']) po(k, quad('#fde68a', k, '#3b2a00', PT, 26)); for (const k of ['RL', 'RO', 'FU', 'FR', 'CF', 'CT', 'IS', 'Un']) po(k + 'x', quad('#e040fb', k === 'RO' ? 'RL' : k, '#fff', PT));
  map.on('styleimagemissing', e => { const [k, ...p] = e.id.split('|'); if (D[k] && !map.hasImage(e.id)) po(e.id, D[k](...p)); });
}
