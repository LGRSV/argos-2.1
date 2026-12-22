// Coordenada em qualquer formato -> {la, lo, como, fora}. SIRGAS 2000, que na prática é o mesmo WGS 84 do GPS.
// Sinal, ordem e fuso que o texto não diz saem do único jeito que cai no Tocantins.
const A = 6378137, F = 1 / 298.257222101, E2 = F * (2 - F), EP = E2 / (1 - E2), K0 = .9996, G = Math.PI / 180, c6 = x => Math.round(x * 1e6) / 1e6;
const noTO = (a, o) => a > -13.9 && a < -4.8 && o > -51.2 && o < -45.3;
const arco = p => A * ((1 - E2 / 4 - 3 * E2 ** 2 / 64 - 5 * E2 ** 3 / 256) * p - (3 * E2 / 8 + 3 * E2 ** 2 / 32 + 45 * E2 ** 3 / 1024) * Math.sin(2 * p) + (15 * E2 ** 2 / 256 + 45 * E2 ** 3 / 1024) * Math.sin(4 * p) - 35 * E2 ** 3 / 3072 * Math.sin(6 * p));
export function llUtm(la, lo, z = Math.floor((lo + 180) / 6) + 1) {
  const p = la * G, s = Math.sin(p), c = Math.cos(p), n = A / Math.sqrt(1 - E2 * s * s), t = Math.tan(p) ** 2, q = EP * c * c, a = c * (lo - (z * 6 - 183)) * G;
  return {z, e: K0 * n * (a + (1 - t + q) * a ** 3 / 6 + (5 - 18 * t + t * t + 72 * q - 58 * EP) * a ** 5 / 120) + 5e5, n: K0 * (arco(p) + n * Math.tan(p) * (a * a / 2 + (5 - t + 9 * q + 4 * q * q) * a ** 4 / 24 + (61 - 58 * t + t * t + 600 * q - 330 * EP) * a ** 6 / 720)) + (la < 0 ? 1e7 : 0)};
}
export function utmLl(x, y, z) {
  const e1 = (1 - Math.sqrt(1 - E2)) / (1 + Math.sqrt(1 - E2)), mu = (y - 1e7) / K0 / (A * (1 - E2 / 4 - 3 * E2 ** 2 / 64 - 5 * E2 ** 3 / 256)), S = Math.sin;
  const p = mu + (3 * e1 / 2 - 27 * e1 ** 3 / 32) * S(2 * mu) + (21 * e1 ** 2 / 16 - 55 * e1 ** 4 / 32) * S(4 * mu) + 151 * e1 ** 3 / 96 * S(6 * mu) + 1097 * e1 ** 4 / 512 * S(8 * mu);
  const s = S(p), c = Math.cos(p), t = Math.tan(p), n = A / Math.sqrt(1 - E2 * s * s), T = t * t, C = EP * c * c, r = A * (1 - E2) / (1 - E2 * s * s) ** 1.5, d = (x - 5e5) / (n * K0);
  const la = p - n * t / r * (d * d / 2 - (5 + 3 * T + 10 * C - 4 * C * C - 9 * EP) * d ** 4 / 24 + (61 + 90 * T + 298 * C + 45 * T * T - 252 * EP - 3 * C * C) * d ** 6 / 720);
  return [la / G, z * 6 - 183 + (d - (1 + 2 * T + C) * d ** 3 / 6 + (5 - 2 * C + 28 * T - 3 * C * C + 8 * EP + 24 * T * T) * d ** 5 / 120) / c / G];
}
// municipios.json -> função que diz em que município está o ponto
export function municipios(F) {
  const L = F.map(f => { const P = (f.geometry.type === 'Polygon' ? [f.geometry.coordinates] : f.geometry.coordinates).map(p => p[0]), x = P.flat(); return {n: f.properties.n, P, b: [Math.min(...x.map(p => p[0])), Math.min(...x.map(p => p[1])), Math.max(...x.map(p => p[0])), Math.max(...x.map(p => p[1]))]}; });
  const dentro = (a, x, y) => { let d = false; for (let i = 0, j = a.length - 1; i < a.length; j = i++) if (a[i][1] > y !== a[j][1] > y && x < (a[j][0] - a[i][0]) * (y - a[i][1]) / (a[j][1] - a[i][1]) + a[i][0]) d = !d; return d; }; let u = null;
  return (la, lo) => { const e = m => lo >= m.b[0] && lo <= m.b[2] && la >= m.b[1] && la <= m.b[3] && m.P.some(p => dentro(p, lo, la)); if (u && e(u)) return u.n; u = L.find(e) || null; return u ? u.n : ''; };
}
const fim = (la, lo, como) => Math.abs(la) <= 90 && Math.abs(lo) <= 180 ? {la: c6(la), lo: c6(lo), como, fora: !noTO(la, lo)} : null;
// a, b na ordem em que foram escritos: conserta sinal e ordem se só assim cair no Tocantins
const arruma = (a, b, como) => { for (const [x, y] of [[a, b], [-Math.abs(a), -Math.abs(b)], [b, a], [-Math.abs(b), -Math.abs(a)]]) if (noTO(x, y)) return fim(x, y, como); return fim(a, b, como); };

const OLC = '23456789CFGHJMPQRVWX';
function plus(cod, ref) {
  let c = cod.toUpperCase(); const [ini, res] = c.split('+');
  if (ini.length < 8) { if (!ref || ini.length % 2) return null; const falta = 8 - ini.length, g = 20 ** (2 - falta / 2), cheio = codigo(ref.la, ref.lo).slice(0, falta) + c, r = plus(cheio); if (!r) return null; let [la, lo] = r; if (la - ref.la > g / 2) la -= g; else if (ref.la - la > g / 2) la += g; if (lo - ref.lo > g / 2) lo -= g; else if (ref.lo - lo > g / 2) lo += g; return [la, lo]; }
  c = ini + res; let la = -90, lo = -180, g = 20; for (let i = 0; i < 10 && i < c.length; i += 2) { la += OLC.indexOf(c[i]) * g; lo += OLC.indexOf(c[i + 1]) * g; if (i < 8 && i + 2 < c.length) g /= 20; }
  let ga = g, go = g; for (const x of c.slice(10)) { ga /= 5; go /= 4; const k = OLC.indexOf(x); la += Math.floor(k / 4) * ga; lo += k % 4 * go; } return [la + ga / 2, lo + go / 2];
}
function codigo(la, lo) { let a = la + 90, o = lo + 180, g = 20, s = ''; for (let i = 0; i < 4; i++) { const x = Math.floor(a / g), y = Math.floor(o / g); s += OLC[x] + OLC[y]; a -= x * g; o -= y * g; g /= 20; } return s; }

function mgrs(z, faixa, col, lin, dig) {
  if (dig.length % 2) return null; const m = dig.length / 2, f = 10 ** (5 - m), L = 'ABCDEFGHJKLMNPQRSTUVWXYZ', e = (L.indexOf(col) % 8 + 1) * 1e5 + +dig.slice(0, m) * f, base = -80 + 8 * 'CDEFGHJKLMNPQRSTUVWX'.indexOf(faixa);
  let n = (L.indexOf(lin) - (z % 2 ? 0 : 5) + 20) % 20 * 1e5 + +dig.slice(m) * f; const piso = llUtm(base, z * 6 - 183, z).n - 1e5; while (n < piso) n += 2e6; return utmLl(e + f / 2, n + f / 2, z);
}

export function coordenada(txt, ref) {
  let s = String(txt || ''); const url = /https?:|geo:|maps\.|waze/i.test(s); if (url) try { s = decodeURIComponent(s.replace(/\+/g, ' ')); } catch {}
  s = s.replace(/[−–—]/g, '-').replace(/[º˚ᵒ°]/g, '°').replace(/[’‘′`´]/g, "'").replace(/[”“″]/g, '"').replace(/''/g, '"').replace(/\u00a0/g, ' ').trim(); let m;
  if (url) { const N = '(-?\\d{1,3}(?:\\.\\d+)?)'; for (const r of [`!3d${N}!4d${N}`, `[?&](?:q|query|ll|sll|daddr|saddr|destination|center|cbll)=(?:loc:)?\\s*${N}\\s*[, ]\\s*${N}(?![\\d°])`, `mlat=${N}&mlon=${N}`, `geo:${N},${N}`, `/(?:place|search|dir)/(?:[^/]*/)?\\s*${N}\\s*,\\s*${N}(?![\\d°])`, `@${N},${N}`, `#map=[\\d.]+/${N}/${N}`]) if ((m = s.match(new RegExp(r, 'i')))) return arruma(+m[1], +m[2], 'link do mapa'); }
  if (!url && (m = s.match(/(?:^|[\s,])([23456789CFGHJMPQRVWX]{2,8}\+[23456789CFGHJMPQRVWX]{2,4})(?=$|[\s,])/i))) { const r = plus(m[1], ref); if (r) return fim(...r, 'Plus Code'); }
  if ((m = s.match(/(?:^|\s)(2[1-5])\s*([C-HJ-NP-X])\s*([A-HJ-NP-Z])\s*([A-HJ-NP-V])\s*(\d[\d ]{2,10}\d)(?!\d)/i))) { const r = mgrs(+m[1], m[2].toUpperCase(), m[3].toUpperCase(), m[4].toUpperCase(), m[5].replace(/ /g, '')); if (r) return fim(...r, 'MGRS'); }
  // UTM: um número de leste e um de norte, em qualquer ordem, com ou sem ponto de milhar
  const g = [...s.matchAll(/(?<![\d.,])(?:\d{1,3}(?:[. ]\d{3}){1,2}(?:,\d+)?|\d{6,7}(?:[.,]\d+)?)(?![\d])/g)].map(x => +(/^\d{1,3}[. ]\d{3}/.test(x[0]) ? x[0].replace(/[. ]/g, '') : x[0]).replace(',', '.')), e = g.find(x => x >= 1e5 && x < 1.3e6), n = g.find(x => x >= 8.3e6 && x < 9.7e6);
  if (e && n && g.length === 2) { const z = s.match(/(?:fuso|zona|zone|utm)\D{0,14}(2[1-5])(?!\d)|(?:^|[^\d.,])(2[1-5])\s?[C-HJ-NP-X](?![A-Z])/i), Z = z ? [+(z[1] || z[2])] : [22, 23]; for (const f of Z) { const [a, o] = utmLl(e, n, f); if (z || noTO(a, o)) return fim(a, o, `UTM ${f}S`); } }
  // graus: decimais, com minutos ou com segundos; com símbolo, com letra ou só com espaço
  const u = s.toUpperCase().replace(/LATITUDE|LONGITUDE|LAT|LONG?|LNG|GRAUS|COORDENADAS?|GPS/g, ' ').replace(/\bSUL\b/g, 'S').replace(/\bNORTE\b/g, 'N').replace(/\bOESTE\b/g, 'W').replace(/\bLESTE\b/g, 'E').replace(/(\d)\s*D(?=\s*\d)/g, '$1°').replace(/(\d)\s*M(?:IN)?(?=\s*\d)/g, "$1'").replace(/(\d)\s*S(?:EG)?(?=\s*[NSEWLO]\b)/g, '$1"');
  const T = [...u.matchAll(/(-?)\s*(\d+(?:[.,]\d+)?)\s*([°'":]?)/g)].map(x => ({neg: !!x[1] && !/\d\s*$/.test(u.slice(0, x.index)), v: +x[2].replace(',', '.'), dec: /[.,]/.test(x[2]), s: x[3]})), gr = T.filter(x => x.s === '°').length, Ls = [...u.matchAll(/(?<![A-Z])[NSEWLO](?![A-Z])/g)].map(x => x[0]);
  const lt = Ls.length === 2 && Ls.filter(x => 'NS'.includes(x)).length === 1 ? Ls : null; let P = null;
  if (gr === 2) { const k = T.findLastIndex(x => x.s === '°'); P = [T.slice(0, k), T.slice(k)]; } else if (!gr && [2, 4, 6].includes(T.length)) P = [T.slice(0, T.length / 2), T.slice(T.length / 2)];
  if (P && P.every(p => p.length <= 3 && p[0].v <= 180 && p.slice(1).every(x => x.v < 60 && !x.neg) && p.slice(0, -1).every(x => !x.dec))) {
    const v = P.map((p, i) => (p[0].v + (p[1] ? p[1].v / 60 : 0) + (p[2] ? p[2].v / 3600 : 0)) * (lt ? 'SWO'.includes(lt[i]) || p[0].neg ? -1 : 1 : p[0].neg ? -1 : 1)), como = P[0].length === 1 ? 'graus decimais' : P[0].length === 2 ? 'graus e minutos' : 'graus, minutos e segundos';
    const r = lt ? 'NS'.includes(lt[0]) ? fim(v[0], v[1], como) : fim(v[1], v[0], como) : arruma(v[0], v[1], como); if (r && (lt || gr || !r.fora || P.every(p => p[0].neg && p[0].dec))) return r;
  }
  if ((m = s.match(/(-?\d{1,2}[.,]\d{3,})\s*[,;\s|/]+\s*(-?\d{1,2}[.,]\d{3,})(?![\d.,])/))) { const r = arruma(+m[1].replace(',', '.'), +m[2].replace(',', '.'), 'graus decimais'); if (r && !r.fora) return r; }
  return null;
}
