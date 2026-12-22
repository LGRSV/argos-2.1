// Lê um arquivo PMTiles aos pedaços: baixa só a faixa de bytes do pedaço do mapa que está na tela.
const CHEIO = new Map();
const gz = async b => new Uint8Array(await new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer());
async function faixa(u, a, n, sinal, vezes = 3) {
  if (CHEIO.has(u)) return CHEIO.get(u).slice(a, a + n);
  let r; try { r = await fetch(u, {headers: {Range: `bytes=${a}-${a + n - 1}`}, signal: sinal}); } catch (e) { if (!vezes || sinal && sinal.aborted) throw e; await new Promise(k => setTimeout(k, 1600 / vezes)); return faixa(u, a, n, sinal, vezes - 1); }      // a internet falhou: tenta de novo
  if (!r.ok) throw new Error(`${u}: ${r.status}`);
  const b = await r.arrayBuffer();
  if (r.status !== 206) CHEIO.set(u, b);                            // rede ou servidor que não lê em pedaços devolve o arquivo inteiro: guarda e não baixa de novo
  return r.status === 206 ? b : b.slice(a, a + n);
}
function indice(b) {
  let p = 0, u = 0; const v = () => { let r = 0, s = 1, c; do { c = b[p++]; r += (c & 127) * s; s *= 128; } while (c > 127); return r; }, n = v(), e = [];
  for (let i = 0; i < n; i++) e.push([u += v(), 0, 0, 0]);
  for (const x of e) x[1] = v();
  for (const x of e) x[2] = v();
  for (let i = 0; i < n; i++) { const o = v(); e[i][3] = o ? o - 1 : e[i - 1][3] + e[i - 1][2]; }
  return e;
}
function numero(z, x, y) {                                          // posição do pedaço na curva de Hilbert
  let d = 0;
  for (let s = 2 ** z / 2; s >= 1; s /= 2) { const a = x & s ? 1 : 0, b = y & s ? 1 : 0; d += s * s * ((3 * a) ^ b); if (!b) { if (a) { x = s - 1 - x; y = s - 1 - y; } [x, y] = [y, x]; } }
  return (4 ** z - 1) / 3 + d;
}
const abertos = {};
const abre = u => abertos[u] ||= faixa(u, 0, 16384).then(async b => { const d = new DataView(b), g = i => Number(d.getBigUint64(8 + i * 8, true)); return {raiz: indice(await gz(b.slice(g(0), g(0) + g(1)))), folhas: g(4), dados: g(6), c: {}}; }).catch(e => { delete abertos[u]; throw e; });
export async function pedaco(u, z, x, y, sinal) {
  const A = await abre(u), id = numero(z, x, y); let D = A.raiz;
  for (let k = 0; k < 4; k++) {
    let a = 0, b = D.length - 1;
    while (a < b) { const m = (a + b + 1) >> 1; if (D[m][0] <= id) a = m; else b = m - 1; }
    const e = D[a]; if (!e || e[0] > id) return null;
    if (!e[1]) { D = await (A.c[e[3]] ||= faixa(u, A.folhas + e[3], e[2]).then(gz).then(indice).catch(x => { delete A.c[e[3]]; throw x; })); continue; }
    return id < e[0] + e[1] ? gz(await faixa(u, A.dados + e[3], e[2], sinal)) : null;
  }
  return null;
}
export function liga(maplibregl) {
  maplibregl.addProtocol('pm', async (p, c) => { const [, u, z, x, y] = p.url.match(/^pm:\/\/(.+)\/(\d+)\/(\d+)\/(\d+)$/), t = await pedaco(u, +z, +x, +y, c.signal); return {data: t ? t.buffer : new ArrayBuffer(0)}; });
}
