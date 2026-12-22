"""Passo 8 - Indicadores de cada alimentador, para a visão de polo, regional e estado. Sai dos arquivos da tela (al/ e sv/), sem conta própria:
assim o polo é sempre a soma dos painéis dos alimentadores. Por alimentador, com as mesmas chaves dos totais do estado:
faixa {aaaammdd ou 0: [T1, T2, T3] em metros}, ins {ano ou 0: metros}, man {classe+departamento+ano: OS}, ger {classe+situação: OS},
nae {classe+n+mês do ano corrente: [ocorrências, consumidor x hora, DEC, FEC, consumidor x hora sem o expurgado, consumidores sem o expurgado, ocorrências expurgadas]}
e nan {ano: ocorrências}. cons = consumidores de cada polo, regional e do estado: DEC e FEC de uma região são divididos por eles (somar o DEC de
conjuntos diferentes não vale). Cada conjunto elétrico fica no polo onde tem mais alimentadores."""
import collections, json, os, sys
import gis as G


def funil(s):
    """Inspeções: todas, feitas, com alguma OS de manutenção gerada e com alguma dessas OS feita."""
    ins = {r[0] for r in s.get("ins", ())}; ger, fez = {r[5] for r in s["ger"]}, {r[5] for r in s["ger"] if r[2] in "EFS"}
    return [len(ins), sum(1 for r in s.get("ins", ()) if r[2]), len(ger & ins), len(fez & ins)]


def municipios(R, FX, ULT, IN, ULTI, uc, trafos, pasta):
    """mun.json: os mesmos números, só com a parte de cada alimentador que fica dentro de cada município. {município: {alimentador: {m, faixa, ins, man, ger, nae, nan, ...}}}"""
    import paineis as PA; from ativos import no_vao
    MU = PA.cadastro(R)[1]; novo = lambda: dict(m=[0, 0, 0], ab=dict(criada=[0, 0, 0], pendente=[0, 0, 0]), faixa=collections.defaultdict(lambda: [0, 0, 0]), ins=collections.defaultdict(lambda: [0, 0, 0]), man=collections.Counter(), ger=collections.Counter(), nae=collections.defaultdict(lambda: [0] * 7), nan=collections.Counter(), os=set(), insp=set(), cob=[0, 0, 0], cli=0); I = collections.defaultdict(novo); q = lambda s: I[MU[R.mun[s]][0] if R.mun[s] in MU else "", R.al[s]]; d8 = lambda d: d.year * 10000 + d.month * 100 + d.day; ab = {k: {s for o in FX if o["sit"] == k for s in o["vaos"]} for k in ("criada", "pendente")}; J = lambda f: json.load(open(os.path.join(pasta, f), encoding="utf-8")); ano = int(J("resumo.json")["bases"]["critica"][:4])
    for s in range(R.N):
        x, c, m = q(s), R.classe[s] - 1, R.m[s]; x["m"][c] += m; x["faixa"][d8(FX[ULT[s]]["dia"]) if ULT[s] is not None else 0][c] += m; x["ins"][IN[ULTI[s]]["dia"].year if ULTI[s] is not None else 0][c] += m
        for k in ab:
            if s in ab[k]: x["ab"][k][c] += m
    for L, k in ((FX, "os"), (IN, "insp")):
        for o in L:
            if o["dia"] and (k == "insp" or o["sit"] == "feita" and not o["parcial"]):
                for y in {(R.mun[s], R.al[s]) for s in o["vaos"]}: I[MU[y[0]][0] if y[0] in MU else "", y[1]][k].add(o["os"])
    for t, s in zip(trafos, no_vao(R, [(t[1], t[2], t[3], t[5]) for t in trafos])):
        if s is not None: q(s)["cli"] += uc.get(t[1], 0)
    for al in {R.al[s] for s in range(R.N)}:
        S = J("sv/%s.json" % al); pt = S["pt"]; w = lambda p: I[p[5], al] if p[5] else None
        for r in S["man"]:
            if x := w(p := pt[r[4]]): x["man"]["%d%s%02d" % (p[3], r[2], r[3] // 10000 % 100)] += 1
        for r in S["ger"]:
            if x := w(p := pt[r[7]]): x["ger"]["%d%s" % (p[3], r[2])] += 1
        for r in S["nae"]:
            if not (x := w(p := pt[r[9]])): continue
            y = r[1] // 10 ** 8; x["nan"][y] += 1
            if y == ano: v = x["nae"]["%dn%02d" % (p[3], r[1] // 10 ** 6 % 100)]; v[0] += 1; v[1] += r[5]; v[2] += r[6]; v[3] += r[7]; v[4] += r[11]; v[5] += r[12]; v[6] += not r[6] and not r[7]
    o = collections.defaultdict(dict)
    for (mu, al), x in sorted(I.items()):
        if mu and sum(x["m"]) > 50 or mu and x["man"]: o[mu][al] = dict(m=[round(v) for v in x["m"]], ab={k: [round(v) for v in w] for k, w in x["ab"].items()}, faixa={k: [round(v) for v in w] for k, w in x["faixa"].items()}, ins={k: [round(v) for v in w] for k, w in x["ins"].items()}, man=dict(x["man"]), ger=dict(x["ger"]), nae={k: [round(v, 5) for v in w] for k, w in x["nae"].items()}, nan=dict(x["nan"]), os=len(x["os"]), insp=len(x["insp"]), cli=x["cli"])
    with open(os.path.join(pasta, "mun.json"), "w", encoding="utf-8") as f: json.dump(o, f, ensure_ascii=False, separators=(",", ":"))
    return len(o), sum(map(len, o.values())), round(os.path.getsize(os.path.join(pasta, "mun.json")) / 1000)


def nae_trecho(pasta):
    """nae.json: NAE do ano em cada trecho, mês a mês, para pintar a rede. [[trecho, classe, [mês, ocorrências, expurgadas, ...]], ...]"""
    J = lambda f: json.load(open(os.path.join(pasta, f), encoding="utf-8")); r0 = J("resumo.json"); ano = int(r0["bases"]["critica"][:4]); T = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0])); cl = {}
    for a in r0["als"]:
        s = J("sv/%s.json" % a[0])
        for r in s["nae"]:
            p = s["pt"][r[9]]
            if r[1] // 10 ** 8 == ano and p[4]: q = T[p[4]][r[1] // 10 ** 6 % 100]; q[0] += 1; q[1] += not r[6] and not r[7]; cl[p[4]] = p[3]
    with open(os.path.join(pasta, "nae.json"), "w", encoding="utf-8") as f: json.dump([[t, cl[t], [x for m in sorted(q) for x in (m, *q[m])]] for t, q in sorted(T.items())], f, separators=(",", ":"))
    return len(T)


def tudo(pasta):
    J = lambda f: json.load(open(os.path.join(pasta, f), encoding="utf-8")); R = J("resumo.json"); I = {}; ano = int(R["bases"]["critica"][:4])
    for a in R["als"]:
        al = a[0]; d = J("al/%s.json" % al); fx, ins = collections.defaultdict(lambda: [0, 0, 0]), collections.defaultdict(lambda: [0, 0, 0]); man, ger, nan = collections.Counter(), collections.Counter(), collections.Counter(); nae = collections.defaultdict(lambda: [0, 0, 0, 0, 0, 0, 0])
        for t in d["tr"]:
            c = t[2] - 1; r = t[6]
            for k, m in t[9].items(): fx[int(k)][c] += m
            for k, m in t[12].items(): ins[int(k) // 10000][c] += m; r -= m
            ins[0][c] += max(0, r)
        s = J("sv/%s.json" % al) if os.path.exists(os.path.join(pasta, "sv", al + ".json")) else dict(pt=[], man=[], ger=[], nae=[]); pt = s["pt"]
        for r in s["man"]: man["%d%s%02d" % (pt[r[4]][3], r[2], r[3] // 10000 % 100)] += 1
        for r in s["ger"]: ger["%d%s" % (pt[r[7]][3], r[2])] += 1
        for r in s["nae"]:
            y = r[1] // 10 ** 8; nan[y] += 1
            if y == ano: q = nae["%dn%02d" % (pt[r[9]][3], r[1] // 10 ** 6 % 100)]; q[0] += 1; q[1] += r[5]; q[2] += r[6]; q[3] += r[7]; q[4] += r[11]; q[5] += r[12]; q[6] += not r[6] and not r[7]      # só os passos que valem no DEC e no FEC: a mesma ocorrência pode ter passo expurgado e passo que conta
        I[al] = dict(ab=d["ab"], faixa=dict(fx), ins={k: v for k, v in ins.items() if any(v)}, man=dict(man), ger=dict(ger), nae={k: [v[0], round(v[1], 1), round(v[2], 5), round(v[3], 5), round(v[4], 1), round(v[5], 1), v[6]] for k, v in nae.items()}, nan=dict(nan), os=sum(1 for o in d["os"] if o[1] == "feita" and not o[11]), insp=sum(1 for r in s.get("ins", ()) if r[2]), cob=d["cob"], fun=funil(s))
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
