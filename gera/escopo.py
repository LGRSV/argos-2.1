"""Página do Escopo e o Excel dela, a partir de escopo.json: cada pedido do dono, a situação dele no 2.1 e o que falta.
Mudou a situação de um pedido: edite escopo.json e rode `python gera/escopo.py`. Situações: tem, parte, falta, so20 (só na página do 2.0), decisao, saiu."""
import collections, json, os, re, sys
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = os.path.join(RAIZ, "site", "escopo"); S = dict(tem="Pronto", parte="Pronto em parte", falta="Falta fazer", so20="Só no ARGOS 2.0", decisao="Espera decisão", saiu="Saiu do pedido"); COR = dict(tem="#22c55e", parte="#facc15", falta="#ef6a5a", so20="#c4b5fd", decisao="#7cb8ff", saiu="#94a3b8")
HTML = """<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><title>ARGOS 2.1 - Escopo</title>
<meta name="viewport" content="width=device-width,initial-scale=1"><style>
:root{--bg:#111314;--p:#1a1e21;--fg:#e9eced;--mu:#a7b0b6;--ln:#3a4248;--ac:#f08a5d}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:17px/1.45 "IBM Plex Sans",system-ui,"Segoe UI",sans-serif}
main{max-width:1240px;margin:auto;padding:28px 24px 60px}a{color:var(--ac)}h1{font-size:34px;margin:6px 0 18px;letter-spacing:-.01em}h2{font-size:22px;margin:36px 0 10px;display:flex;gap:12px;align-items:baseline}h2 span{color:var(--mu);font-weight:500;font-size:17px}
button,input,select{font:inherit;color:inherit;background:var(--p);border:2px solid var(--ln);border-radius:12px;min-height:48px;padding:8px 14px}button{cursor:pointer}button:hover{border-color:#8c98a0}:focus-visible{outline:3px solid #fde047;outline-offset:2px}
.num{display:grid;grid-template-columns:repeat(6,1fr);gap:12px}.num button{text-align:left;padding:14px 16px;border-radius:14px}.num b{display:block;font-size:34px;line-height:1.1;font-variant-numeric:tabular-nums;color:var(--c)}.num button[aria-pressed=true]{background:#262c30;border-color:var(--c)}
.bar{display:flex;height:12px;border-radius:6px;overflow:hidden;gap:2px;margin:14px 0 0}.bar i{background:var(--c)}
.fil{display:flex;flex-wrap:wrap;gap:10px;margin:16px 0 0}.fil input{flex:1 1 280px}.fil a{display:inline-flex;align-items:center;min-height:48px;padding:8px 18px;border-radius:12px;background:var(--ac);color:#14181b;font-weight:700;text-decoration:none}
.r{border-top:1px solid var(--ln);padding:14px 0;display:grid;grid-template-columns:150px 1fr 120px;gap:18px;content-visibility:auto;contain-intrinsic-size:110px}.r i{font-style:normal;font-weight:600;color:var(--c)}.r b{display:block;font-size:18px;line-height:1.3;margin-bottom:3px}.r p{margin:4px 0;color:var(--mu)}.r em{font-style:normal;font-weight:600}.r time{color:var(--mu);text-align:right}
@media(max-width:900px){.num{grid-template-columns:1fr 1fr}}@media(max-width:760px){main{padding:18px 16px 50px}.r{grid-template-columns:1fr;gap:4px}.r time{text-align:left}h1{font-size:28px}}
</style></head><body><main><a href="../">ARGOS 2.1</a><h1>Escopo</h1><div class="num" id="n"></div><div class="bar" id="b" aria-hidden="true"></div>
<div class="fil"><input id="q" type="search" placeholder="Buscar no escopo" aria-label="Buscar no escopo"><select id="t" aria-label="Tema"></select><select id="p" aria-label="Prioridade"><option value="">Toda prioridade</option><option value="alta">Prioridade alta</option><option value="media">Prioridade média</option><option value="baixa">Prioridade baixa</option></select><a href="ARGOS 2.1 - Escopo.xlsx" download>Baixar em Excel</a></div>
<div id="l"></div></main><script>window.E=__DADOS__;</script><script>
const S = __S__, C = __C__, $ = i => document.getElementById(i); let sit = '';
const br = d => d ? d.split('-').reverse().join('/') : '', nf = x => x.toLocaleString('pt-BR'), sa = s => s.normalize('NFD').replace(/[\\u0300-\\u036f]/g, '').toLowerCase();
$('t').innerHTML = '<option value="">Todos os temas</option>' + E.temas.map(([k, n]) => `<option value="${k}">${n}</option>`).join(''); E.r.forEach(r => r.x = sa(r.i + ' ' + r.t + ' ' + r.r + ' ' + (r.f || '')));
function mostra() { const q = sa($('q').value.trim()).split(/\\s+/).filter(Boolean), t = $('t').value, p = $('p').value, base = E.r.filter(r => (!t || r.m === t) && (!p || r.p === p) && q.every(w => r.x.includes(w))), n = k => base.filter(r => r.s === k).length;
  $('n').innerHTML = Object.keys(S).map(k => `<button style="--c:${C[k]}" data-s="${k}" aria-pressed="${sit === k}"><b>${nf(n(k))}</b>${S[k]}</button>`).join(''); $('b').innerHTML = Object.keys(S).filter(n).map(k => `<i style="--c:${C[k]};flex:${n(k)}"></i>`).join('');
  const v = base.filter(r => !sit || r.s === sit); $('l').innerHTML = E.temas.map(([k, n]) => { const x = v.filter(r => r.m === k); return x.length ? `<h2>${n}<span>${nf(x.length)}</span></h2>` + x.map(r => `<div class="r"><i style="--c:${C[r.s]}">${S[r.s]}</i><div><b>${r.t}</b>${r.f ? `<em>${r.f}</em>` : ''}<p>${r.r}</p></div><time>${br(r.d)}</time></div>`).join('') : ''; }).join('') || '<h2>Nada encontrado</h2>'; }
$('n').onclick = e => { const b = e.target.closest('button'); if (b) { sit = sit === b.dataset.s ? '' : b.dataset.s; mostra(); } };
let h; $('q').oninput = () => { clearTimeout(h); h = setTimeout(mostra, 120); }; $('t').onchange = $('p').onchange = mostra; mostra();
</script></body></html>
"""


def excel(E, arq):
    import xlsxwriter
    w = xlsxwriter.Workbook(arq); az = w.add_format(dict(bold=1, bg_color="#BDD7EE", border=1, text_wrap=1, valign="vcenter")); tx = w.add_format(dict(text_wrap=1, valign="top")); c = w.add_format(dict(valign="top", align="center")); a, b = w.add_worksheet("Resumo"), w.add_worksheet("Escopo"); N = dict(E["temas"]); cab = ["Código", "Tema", "Pedido", "O que tem de fazer", "Situação", "O que falta", "Prioridade", "Pedido em"]; L = E["r"]
    b.add_table(0, 0, len(L), 7, dict(name="Escopo", style="Table Style Light 9", data=[[r["i"], N[r["m"]], r["t"], r["r"], S[r["s"]], r.get("f", ""), r["p"].replace("media", "média").capitalize(), "/".join(reversed(r["d"].split("-"))) if r["d"] else ""] for r in L], columns=[dict(header=h, header_format=az, format=tx if i in (2, 3, 5) else c) for i, h in enumerate(cab)]))
    for i, l in enumerate([10, 26, 42, 80, 18, 50, 11, 12]): b.set_column(i, i, l)
    b.freeze_panes(1, 3); a.set_column(0, 0, 32); a.set_column(1, 7, 17); a.write_row(0, 0, ["Tema", *S.values(), "Total"], az); T = [t for t in E["temas"] if any(r["m"] == t[0] for r in L)]
    for i, (k, n) in enumerate(T, 1):
        a.write(i, 0, n)
        for j, s in enumerate(S): a.write_formula(i, j + 1, "=COUNTIFS(Escopo[Tema],$A%d,Escopo[Situação],%s$1)" % (i + 1, chr(66 + j)), None, sum(r["m"] == k and r["s"] == s for r in L))
        a.write_formula(i, 7, "=SUM(B%d:G%d)" % (i + 1, i + 1), None, sum(r["m"] == k for r in L))
    n = len(T) + 1; a.write(n, 0, "Total", az)
    for j in range(7): a.write_formula(n, j + 1, "=SUM(%s2:%s%d)" % (chr(66 + j), chr(66 + j), n), az, sum(j == 6 or r["s"] == list(S)[j] for r in L))
    a.freeze_panes(1, 1); w.close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); E = json.load(open(os.path.join(RAIZ, "escopo.json"), encoding="utf-8")); j = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    with open(os.path.join(D, "index.html"), "w", encoding="utf-8", newline="\n") as f: f.write(HTML.replace("__DADOS__", j(E)).replace("__S__", j(S)).replace("__C__", j(COR)))
    excel(E, os.path.join(D, "ARGOS 2.1 - Escopo.xlsx")); print(len(E["r"]), dict(collections.Counter(r["s"] for r in E["r"])))
