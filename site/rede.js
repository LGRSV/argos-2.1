// Rede de um alimentador, vão a vão, na memória da tela: acha o ponto do clique, o pedaço, o caminho e o que vem depois.
// Tudo anda pelo fio, nunca em linha reta. Um recorte é um Map: vão -> [[de, até], ...] em metros a partir da ponta de cima.
const RT = 6371008.8, GR = Math.PI / 180;
export const metros = (a, b) => { const x = (b[1] - a[1]) * GR * Math.cos((a[0] + b[0]) / 2 * GR), y = (b[0] - a[0]) * GR; return Math.hypot(x, y) * RT; };
const abreCorrida = c => { const o = []; for (let i = 0; i < c.length; i += 2) for (let k = 0; k < c[i + 1]; k++) o.push(c[i]); return o; };
export function rede(J, al) {
  const N = J.p.length, pai = new Int32Array(N), filhos = Array.from({length: N}, () => []), G = new Array(N), m = J.m.map(x => x / 10), t = abreCorrida(J.t), lim = abreCorrida(J.l), ins = abreCorrida(J.n), ac = new Array(N), dist = new Float64Array(N);
  for (let i = 0; i < N; i++) {
    const p = J.p[i] ? i - J.p[i] : -1; pai[i] = p; if (p >= 0) filhos[p].push(i); let s = J.g[i], k = 0, u = p >= 0 ? G[p].at(-1) : null, novo = !u; if (s[0] === '!') { novo = true; k = 1; }
    const P = novo ? [] : [u]; let a = u ? Math.round(u[0] * 1e5) : 0, b = u ? Math.round(u[1] * 1e5) : 0;
    while (k < s.length) { const v = [0, 0]; for (const j of [0, 1]) { let r = 0, h = 0, c; do { c = s.charCodeAt(k++) - 63; r |= (c & 31) << h; h += 5; } while (c >= 32); v[j] = r & 1 ? ~(r >> 1) : r >> 1; } a += v[0]; b += v[1]; P.push([a / 1e5, b / 1e5]); }
    if (P.length < 2) P.push(P[0]); G[i] = P; const L = [0]; for (let q = 1; q < P.length; q++) L.push(L[q - 1] + metros(P[q - 1], P[q])); const f = L.at(-1) ? m[i] / L.at(-1) : 1; ac[i] = L.map(x => x * f); dist[i] = (p >= 0 ? dist[p] : 0) + m[i];
  }
  const porTrecho = new Map(); t.forEach((x, i) => (porTrecho.get(x) || porTrecho.set(x, []).get(x)).push(i));
  const ativos = new Map(); for (const [i, L] of Object.entries(J.d)) for (const n of L) ativos.set(n, +i);
  const sz = x => String(x).toUpperCase().replace(/^0+(?=\d)/, ''), semZero = new Map(), saem = new Map(); for (const [n, i] of ativos) semZero.set(sz(n), i); for (const [i, L] of Object.entries(J.d)) for (const n of L) (saem.get(n) || saem.set(n, []).get(n)).push(+i);      // vãos que saem do poste de cada chave
  // casa rápida para achar o vão perto do clique
  const C = .01, casa = new Map(), ch = (a, b) => Math.floor(a / C) + ',' + Math.floor(b / C); for (let i = 0; i < N; i++) { const s = new Set(); const P = G[i]; for (let q = 1; q < P.length; q++) { const n = Math.max(1, Math.ceil(Math.max(Math.abs(P[q][0] - P[q - 1][0]), Math.abs(P[q][1] - P[q - 1][1])) / C)); for (let z = 0; z <= n; z++) s.add(ch(P[q - 1][0] + (P[q][0] - P[q - 1][0]) * z / n, P[q - 1][1] + (P[q][1] - P[q - 1][1]) * z / n)); } for (const k of s) (casa.get(k) || casa.set(k, []).get(k)).push(i); }
  const ponto = (i, d) => { const L = ac[i], P = G[i]; if (d <= 0) return [...P[0]]; if (d >= m[i]) return [...P.at(-1)]; let q = 1; while (q < L.length - 1 && L[q] < d) q++; const f = Math.min(1, (d - L[q - 1]) / (L[q] - L[q - 1] || 1));      // há vão de 1 metro sem comprimento no desenho
    return [P[q - 1][0] + (P[q][0] - P[q - 1][0]) * f, P[q - 1][1] + (P[q][1] - P[q - 1][1]) * f]; };
  const R = {al, N, pai, filhos, G, m, t, lim, ins, dist, fase: J.f, poste: J.o, ativos, porTrecho, ponto, fx: J.x || {}, ix: J.y || {}, px: J.z || {},
    dev: i => J.d[i] || [], saem: n => saem.get(n) || [], acha: n => { const i = semZero.get(sz(n)); if (i !== undefined) return {i, d: 0, cod: J.d[i].find(q => sz(q) === sz(n))}; const k = J.o.findIndex(p => String(p) === String(n)); return k < 0 ? null : {i: k, d: m[k], poste: J.o[k]}; },
    // ponto da rede mais perto de (la, lo): {i, d metros no vão, la, lo, dist}. ok(i) filtra. raio em metros
    perto(la, lo, raio, ok = () => true) { const n = Math.ceil(raio / (C * 111000)) + 1, a0 = Math.floor(la / C), b0 = Math.floor(lo / C), k = Math.cos(la * GR), vis = new Set(); let M = null; for (let a = a0 - n; a <= a0 + n; a++) for (let b = b0 - n; b <= b0 + n; b++) for (const i of casa.get(a + ',' + b) || []) { if (vis.has(i)) continue; vis.add(i); if (!ok(i)) continue; const P = G[i]; for (let q = 1; q < P.length; q++) { const x1 = (P[q - 1][1] - lo) * k, y1 = P[q - 1][0] - la, dx = (P[q][1] - P[q - 1][1]) * k, dy = P[q][0] - P[q - 1][0], l = dx * dx + dy * dy, f = l ? Math.max(0, Math.min(1, -(x1 * dx + y1 * dy) / l)) : 0, d = Math.hypot(x1 + f * dx, y1 + f * dy) * GR * RT; if (d <= raio && (!M || d < M.dist)) M = {i, d: ac[i][q - 1] + (ac[i][q] - ac[i][q - 1]) * f, dist: d}; } } if (M) [M.la, M.lo] = ponto(M.i, M.d); return M; },
    // encaixa no poste (ponta do vão) se estiver perto; senão, de 5 em 5 metros
    encaixa(p, tol) { const {i, d} = p; const f = m[i] - d, x = Math.min(d, f) < tol ? (d < f ? 0 : m[i]) : Math.round(d / 5) * 5; const [la, lo] = ponto(i, x); return {...p, d: x, la, lo, poste: x === m[i] ? J.o[i] : x === 0 && pai[i] >= 0 ? J.o[pai[i]] : 0}; },
    // parte entre duas derivações ou dispositivos, dentro do mesmo trecho
    parte(i) { const x = t[i], L = [i], so = j => filhos[j].filter(f => t[f] === x), livre = (de, para) => so(de).length === 1 && filhos[de].length === 1 && !(J.d[para] || []).length; let a = i; while (pai[a] >= 0 && t[pai[a]] === x && livre(pai[a], a)) { a = pai[a]; L.unshift(a); } a = i; while (so(a).length === 1 && livre(a, so(a)[0])) { a = so(a)[0]; L.push(a); } return L; },
    trecho: x => porTrecho.get(x) || [],
    // do ponto para a frente, dentro do mesmo trecho (para nos ativos que abrem outro)
    adiante(i) { const o = [], p = [i]; while (p.length) { const j = p.pop(); o.push(j); for (const f of filhos[j]) if (t[f] === t[i]) p.push(f); } return o; },
    // caminho pelo fio entre dois pontos {i, d}. Devolve o recorte ou null se não houver ligação
    caminho(a, b, max = 1e9) { const sobe = i => { const o = []; while (i >= 0 && o.length < max) { o.push(i); i = pai[i]; } return o; }, r = new Map(), poe = (i, x, y) => { if (Math.abs(y - x) > .01) (r.get(i) || r.set(i, []).get(i)).push([Math.min(x, y), Math.max(x, y)]); }; if (a.i === b.i) { poe(a.i, a.d, b.d); return r; } const A = sobe(a.i), B = sobe(b.i); const sb = new Set(B), sa = new Set(A); if (!A.some(j => sb.has(j)) && (max < 1e9 || G[A.at(-1)][0] + '' !== G[B.at(-1)][0] + '')) return null; if (sb.has(a.i)) { poe(a.i, a.d, m[a.i]); for (const j of B) { if (j === a.i) break; j === b.i ? poe(j, 0, b.d) : poe(j, 0, m[j]); } return r; } if (sa.has(b.i)) return R.caminho(b, a, max); for (const j of A) { if (sb.has(j)) break; j === a.i ? poe(j, 0, a.d) : poe(j, 0, m[j]); } for (const j of B) { if (sa.has(j)) break; j === b.i ? poe(j, 0, b.d) : poe(j, 0, m[j]); } return r; },
    // linhas soltas [la, lo] coladas na rede: faixas salvas no 2.0, onde os vãos tinham outros nomes
    cola(ls) { const r = new Map(); for (const l of ls) { let a = null; for (let q = 0; q < l.length; q++) { const p = l[Math.max(0, q - 1)], u = l[q], n = Math.max(1, Math.ceil(metros(p, u) / 25)); for (let k = q ? 1 : n; k <= n; k++) { const x = R.perto(p[0] + (u[0] - p[0]) * k / n, p[1] + (u[1] - p[1]) * k / n, 25), c = a && x && R.caminho(a, x, 12); if (c && R.tamanho(c) < 160) for (const [i, L] of c) r.set(i, [...(r.get(i) || []), ...L]); a = x; } } } return soma(new Map(), r); },
    // linhas [lo, la] de um recorte, emendadas
    linhas(rec) { const o = []; for (const i of [...rec.keys()].sort((a, b) => a - b)) for (const [x, y] of rec.get(i)) { const L = ac[i], P = [ponto(i, x)]; for (let q = 0; q < G[i].length; q++) if (L[q] > x + .01 && L[q] < y - .01) P.push(G[i][q]); P.push(ponto(i, y)); const c = P.map(p => [p[1], p[0]]), u = o.at(-1); if (u && u.at(-1)[0] === c[0][0] && u.at(-1)[1] === c[0][1]) u.push(...c.slice(1)); else o.push(c); } return o; },
    inteiro: L => new Map(L.map(i => [i, [[0, m[i]]]])),
    tamanho: rec => { let s = 0; for (const L of rec.values()) for (const [a, b] of L) s += b - a; return s; },
    // recorte de uma OS: intervalos [começo, quantos] que vêm do gerador
    daOS: ix => { const r = new Map(); for (let k = 0; k < ix.length; k += 2) for (let q = 0; q < ix[k + 1]; q++) r.set(ix[k] + q, [[0, m[ix[k] + q]]]); return r; },
  };
  return R;
}
// contas entre recortes: soma, tira e intersecção, vão a vão
const junta = L => { L.sort((a, b) => a[0] - b[0]); const o = []; for (const [a, b] of L) if (o.length && a <= o.at(-1)[1] + .01) o.at(-1)[1] = Math.max(o.at(-1)[1], b); else o.push([a, b]); return o; };
export const soma = (A, B) => { const r = new Map([...A].map(([i, L]) => [i, L.map(x => [...x])])); for (const [i, L] of B) r.set(i, junta([...(r.get(i) || []), ...L.map(x => [...x])])); return r; };
export const tira = (A, B) => { const r = new Map(); for (const [i, L] of A) { let o = L.map(x => [...x]); for (const [a, b] of B.get(i) || []) o = o.flatMap(([x, y]) => b <= x || a >= y ? [[x, y]] : [[x, a], [b, y]].filter(([p, q]) => q - p > .01)); if (o.length) r.set(i, o); } return r; };
export const comum = (A, B) => { const r = new Map(); for (const [i, L] of A) { const o = []; for (const [a, b] of L) for (const [x, y] of B.get(i) || []) { const p = Math.max(a, x), q = Math.min(b, y); if (q - p > .01) o.push([p, q]); } if (o.length) r.set(i, o); } return r; };
export const tem = (A, i, d) => (A.get(i) || []).some(([a, b]) => d >= a - .01 && d <= b + .01);
