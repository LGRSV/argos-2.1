// Toda rede tem de funcionar no Ctrl+M: abre os alimentadores um a um, escolhe cada trecho inteiro, descreve, desenha e acha os pontos.
// Uso: node testes/rede.mjs pasta_dos_dados
import {readFileSync, readdirSync} from 'node:fs';
const D = process.argv[2], J = f => JSON.parse(readFileSync(`${D}/${f}`, 'utf8')), {rede} = await import('../site/rede.js'); let n = 0, ruim = [], km = 0;
for (const f of readdirSync(D + '/net')) {
  const al = f.slice(0, -5), R = rede(J('net/' + f), al), d = J('al/' + f);
  for (const t of d.tr) { n++; try { const L = R.trecho(t[0]), rec = R.inteiro(L), g = R.linhas(rec), m = R.tamanho(rec); km += m / 1000; if (!L.length || !g.length || g.some(l => l.length < 2 || l.some(p => !Number.isFinite(p[0]) || !Number.isFinite(p[1])))) throw new Error('desenho vazio'); if (Math.abs(m - t[6]) > L.length + 2) throw new Error(`metros ${Math.round(m)} e ${t[6]}`); for (const i of L) for (const x of [0, .5, 1]) { const p = R.ponto(i, R.m[i] * x); if (!Number.isFinite(p[0])) throw new Error('ponto'); } } catch (e) { ruim.push(`${al} ${t[1]}: ${e.message}`); } }
}
console.log(`trechos ${n}, ${Math.round(km)} km, com problema: ${ruim.length}`, ruim.slice(0, 12).join('; ')); process.exit(ruim.length ? 1 : 0);
