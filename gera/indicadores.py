"""Passo 8 - Indicadores de cada alimentador, para a visão de polo, regional e estado. Sai dos arquivos da tela (al/ e sv/), sem conta própria:
assim o polo é sempre a soma dos painéis dos alimentadores. Por alimentador, com as mesmas chaves dos totais do estado:
faixa {aaaamm ou 0: [T1, T2, T3] em metros}, ins {ano ou 0: metros}, man {classe+departamento+ano: OS}, ger {classe+situação: OS},
nae {classe+n+mês do ano corrente: [ocorrências, consumidor x hora, DEC, FEC, consumidor x hora sem o expurgado, consumidores sem o expurgado]}
e nan {ano: ocorrências}. cons = consumidores de cada polo, regional e do estado: DEC e FEC de uma região são divididos por eles (somar o DEC de
conjuntos diferentes não vale). Cada conjunto elétrico fica no polo onde tem mais alimentadores."""
import collections, json, os, sys
import gis as G


def tudo(pasta):
    J = lambda f: json.load(open(os.path.join(pasta, f), encoding="utf-8")); R = J("resumo.json"); I = {}; ano = int(R["bases"]["critica"][:4])
    for a in R["als"]:
        al = a[0]; d = J("al/%s.json" % al); fx, ins = collections.defaultdict(lambda: [0, 0, 0]), collections.defaultdict(lambda: [0, 0, 0]); man, ger, nan = collections.Counter(), collections.Counter(), collections.Counter(); nae = collections.defaultdict(lambda: [0, 0, 0, 0, 0, 0])
        for t in d["tr"]:
            c = t[2] - 1; r = t[6]
            for k, m in t[9].items(): fx[int(k) // 100][c] += m
            for k, m in t[12].items(): ins[int(k) // 10000][c] += m; r -= m
            ins[0][c] += max(0, r)
        s = J("sv/%s.json" % al) if os.path.exists(os.path.join(pasta, "sv", al + ".json")) else dict(pt=[], man=[], ger=[], nae=[]); pt = s["pt"]
        for r in s["man"]: man["%d%s%02d" % (pt[r[4]][3], r[2], r[3] // 10000 % 100)] += 1
        for r in s["ger"]: ger["%d%s" % (pt[r[7]][3], r[2])] += 1
        for r in s["nae"]:
            y = r[1] // 10 ** 8; nan[y] += 1
            if y == ano: q = nae["%dn%02d" % (pt[r[9]][3], r[1] // 10 ** 6 % 100)]; q[0] += 1; q[1] += r[5]; q[2] += r[6]; q[3] += r[7]; q[4] += r[11]; q[5] += r[12]      # só os passos que valem no DEC e no FEC: a mesma ocorrência pode ter passo expurgado e passo que conta
        I[al] = dict(ab={q: [sum(o[9][c] for o in d["os"] if o[1] == q) for c in range(3)] for q in ("criada", "pendente")}, faixa=dict(fx), ins={k: v for k, v in ins.items() if any(v)}, man=dict(man), ger=dict(ger), nae={k: [v[0], round(v[1], 1), round(v[2], 5), round(v[3], 5), round(v[4], 1), round(v[5], 1)] for k, v in nae.items()}, nan=dict(nan), os=sum(1 for o in d["os"] if o[1] == "feita" and not o[11]), insp=sum(1 for r in s.get("ins", ()) if r[2]))
    with open(os.path.join(G.RAIZ, "base", "conjuntos.json"), encoding="utf-8") as f: C = json.load(f)
    onde = collections.defaultdict(collections.Counter); cons = dict(polo=collections.Counter(), reg=collections.Counter(), to=0); reg = {a[2]: a[3] for a in R["als"]}
    for a in R["als"]:
        if a[0] in C["alimentadores"]: onde[C["alimentadores"][a[0]]][a[2]] += 1
    for k, x in C["conjuntos"].items():
        cons["to"] += x["cc"]
        if onde[k]: p = onde[k].most_common(1)[0][0]; cons["polo"][p] += x["cc"]; cons["reg"][reg[p]] += x["cc"]
    with open(os.path.join(pasta, "indicadores.json"), "w", encoding="utf-8") as f: json.dump(dict(ano=ano, cons=cons, al=I), f, ensure_ascii=False, separators=(",", ":"))
    return len(I), round(os.path.getsize(os.path.join(pasta, "indicadores.json")) / 1000)


if __name__ == "__main__": print(tudo(sys.argv[1]))
