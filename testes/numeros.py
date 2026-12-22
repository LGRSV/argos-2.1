"""Confere se os números são os mesmos em todas as visões: base de origem, mapa (os pedaços publicados), arquivos dos painéis e totais do estado.
Uso: numeros.py pasta_dos_dados [conferencia.json com os totais contados direto na base]. Sai com erro se algo não bater."""
import collections, gzip, json, os, struct, sys
sys.stdout.reconfigure(encoding="utf-8"); D = sys.argv[1]; E = []; J = lambda f: json.load(open(os.path.join(D, f), encoding="utf-8")); R, SV = J("resumo.json"), J("servicos.json")


def ve(nome, a, b, tol=0):
    ok = abs(a - b) <= tol; print("%s  %-58s %14s %14s" % ("ok    " if ok else "ERRADO", nome, f"{a:,.0f}", f"{b:,.0f}"))
    if not ok: E.append(nome)


def pmtiles(arq, z):
    """Todas as feições de um zoom: (camada, tipo, atributos)."""
    b = open(os.path.join(D, arq), "rb").read(); h = struct.unpack("<8Q", b[8:72]); vi = lambda b, p: _vi(b, p)
    def dire(o, n):
        d = gzip.decompress(b[o:o + n]); p = 0; n, p = _vi(d, p); E_, u = [], 0
        for _ in range(n): v, p = _vi(d, p); u += v; E_.append([u, 0, 0, 0])
        for k in (1, 2):
            for e in E_: e[k], p = _vi(d, p)
        for i, e in enumerate(E_): v, p = _vi(d, p); e[3] = v - 1 if v else E_[i - 1][3] + E_[i - 1][2]
        return E_
    a, f = (4 ** z - 1) // 3, (4 ** (z + 1) - 1) // 3; P = []
    for e in dire(h[0], h[1]):
        if e[1]: P.append(e)
        else: P += dire(h[4] + e[3], e[2])
    for i, run, n, o in P:
        if a <= i < f: yield from camadas(gzip.decompress(b[h[6] + o:h[6] + o + n]))


def _vi(b, p):
    r = s = 0
    while True:
        c = b[p]; p += 1; r |= (c & 127) << s; s += 7
        if c < 128: return r, p


def campos(b):
    p = 0
    while p < len(b):
        k, p = _vi(b, p); t = k & 7
        if t == 0: v, p = _vi(b, p)
        elif t == 2: n, p = _vi(b, p); v = b[p:p + n]; p += n
        else: raise ValueError(t)
        yield k >> 3, v


def camadas(b):
    for _, c in campos(b):
        nome, F, K, V = "", [], [], []
        for k, v in campos(c):
            if k == 1: nome = v.decode()
            elif k == 2: F.append(v)
            elif k == 3: K.append(v.decode())
            elif k == 4: x = next(campos(v)); V.append(x[1].decode() if x[0] == 1 else x[1])
        for f in F:
            i, tg = None, []
            for k, v in campos(f):
                if k == 1: i = v
                elif k == 2:
                    p = 0
                    while p < len(v): x, p = _vi(v, p); tg.append(x)
            yield nome, i, {K[tg[j]]: V[tg[j + 1]] for j in range(0, len(tg), 2)}


als = [a[0] for a in R["als"]]; km = [0, 0, 0]; fx = collections.defaultdict(lambda: [0, 0, 0]); ins = collections.defaultdict(lambda: [0, 0, 0]); ntr = 0; ids = {}; som = collections.Counter(); al_km = {}
for a in als:
    d = J(f"al/{a}.json"); k = [0, 0, 0]
    for t in d["tr"]:
        c = t[2] - 1; k[c] += t[6]; ntr += 1; ids[t[0]] = (a, t[2], t[1])
        for q, m in t[9].items(): fx[int(q) // 100 if int(q) else 0][c] += m
        r = t[6]
        for q, m in t[12].items(): ins[int(q) // 10000][c] += m; r -= m
        ins[0][c] += r
        if abs(sum(t[9].values()) - t[6]) > len(t[9]) + 1: E.append(f"{a} {t[1]}: faixa não soma o trecho")
    al_km[a] = k; km = [x + y for x, y in zip(km, k)]
    if len({t[1] for t in d["tr"]}) != len(d["tr"]): E.append(a + ": nome de trecho repetido")
print("== km da rede, por classe: total do estado x soma dos alimentadores"); [ve(f"T{c + 1} (m)", R["km"][c], km[c], ntr) for c in range(3)]; ve("alimentadores com km diferente do painel", 0, sum(1 for a in R["als"] if any(abs(x - y) > a[6][i] + 1 for i, (x, y) in enumerate(zip(a[5], al_km[a[0]])))))
print("== faixa e inspeção: a soma das situações dá a rede inteira"); T = lambda q: [sum(v[c] for v in q.values()) for c in range(3)]
for c in range(3): ve(f"faixa T{c + 1}: anos + sem registro", T(fx)[c], R["km"][c], ntr); ve(f"faixa T{c + 1}: legenda do estado", sum(v[c] for v in R["faixa"].values()), R["km"][c], 200); ve(f"inspeção T{c + 1}: legenda do estado", sum(v[c] for v in SV["ins"].values()), R["km"][c], 200)
ano = collections.defaultdict(lambda: [0, 0, 0]); an2 = collections.defaultdict(lambda: [0, 0, 0])
for q, v in fx.items():
    for c in range(3): ano[q // 100][c] += v[c]
for q, v in R["faixa"].items():
    for c in range(3): an2[int(q) // 10000][c] += v[c]
for y in sorted(ano): ve(f"faixa {y or 'sem registro'}: alimentadores x estado (m)", sum(ano[y]), sum(an2[y]), 40000)
for y in sorted(ins): ve(f"inspeção {y or 'sem inspeção'}: alimentadores x estado (m)", sum(ins[y]), sum(SV["ins"].get(str(y), [0, 0, 0])), 40000)
print("== pontos do mapa x arquivos dos alimentadores x totais do estado"); ct = {k: collections.Counter() for k in ("man", "ger", "nae", "exp")}; SV["exp"] = {k: v for k, v in SV["nae"].items() if k[1] == "x"}; SV["nae"] = {k: v for k, v in SV["nae"].items() if k[1] != "x"}; qual = lambda c, k: "exp" if c == "nae" and k[1] == "x" else c; AN = max(int(str(r[1])[:4]) for a in als for r in J(f"sv/{a}.json")["nae"][:1]); fora = SV["fora"]; nl = collections.Counter()
for a in als:
    p = os.path.join(D, "sv", a + ".json")
    if not os.path.exists(p): continue
    s = J(f"sv/{a}.json"); pt = s["pt"]
    for r in s["man"]: ct["man"]["%d%s%02d" % (pt[r[4]][3], r[2], r[3] // 10000 % 100)] += 1; nl["man"] += not pt[r[4]][1]
    for r in s["ger"]: ct["ger"]["%d%s" % (pt[r[7]][3], r[2])] += 1; nl["ger"] += not pt[r[7]][1]
    for r in s["nae"]:
        if str(r[1]).startswith(str(AN)): ct["nae"]["%dn%02d" % (pt[r[9]][3], r[1] // 1000000 % 100)] += 1; nl["nae"] += not pt[r[9]][1]
        if str(r[1]).startswith(str(AN)) and not r[6] and not r[7]: ct["exp"]["%dx%02d" % (pt[r[9]][3], r[1] // 1000000 % 100)] += 1; nl["exp"] += not pt[r[9]][1]
    for x in pt:
        if x[4] and (ids.get(x[4], ("",))[0] != a or ids[x[4]][1] != x[3]): E.append(f"{a}: ativo {x[0]} com trecho ou classe de outro lugar")
mp = {k: collections.Counter() for k in ct}; mp0 = {k: collections.Counter() for k in ct}
for c, _, at in pmtiles("serv.pmtiles", 14):
    for k, v in at.items():
        if k != "a": mp[qual(c, k)][k] += v
for c, _, at in pmtiles("serv.pmtiles", 6):
    for k, v in at.items():
        if k != "a" and c.endswith("0"): mp0[qual(c[:-1], k)][k] += v
for k, n in (("man", "Manutenção (OS)"), ("ger", "Insp→manut (OS)"), ("nae", "NAE (ocorrências)"), ("exp", "NAE expurgadas")):
    f = sum(SV[k].values()); ve(n + ": legenda do estado x alimentadores", f, sum(ct[k].values())); ve(n + ": mapa de perto x com lugar", sum(mp[k].values()), sum(ct[k].values()) - nl[k]); ve(n + ": mapa de longe x de perto", sum(mp0[k].values()), sum(mp[k].values()))
    ve(n + ": classe a classe, painel x legenda", 0, sum(abs(ct[k][q] - SV[k].get(q, 0)) for q in set(ct[k]) | set(SV[k]) if q[0] != "0"))
    ve(n + ": classe a classe, mapa x legenda", 0, sum(abs(mp[k][q] - SV[k].get(q, 0)) for q in set(mp[k]) | set(SV[k]) if q[0] != "0"))
print("== TMAE: totais do estado x um a um x mapa"); TM = J("tmae.json"); a4 = lambda x: [round(v) for v in x]; pn = collections.defaultdict(lambda: [0, 0, 0, 0]); um = collections.defaultdict(lambda: [0, 0, 0, 0]); vg = {i for i, s in enumerate(TM["subcausas"]) if s.startswith(("Árvore", "Eucalipto"))}; ma = TM["causas"].index("Meio ambiente"); mt = collections.Counter(); esp = collections.Counter()
for a, x in TM["al"].items():
    for k, v in x.items():
        for i in range(4): pn[(a, k)][i] += v[i]
for a in als:
    t = J(f"tm/{a}.json")
    for r in t["tm"]:
        if r[1] // 10 ** 8 != TM["ano"]: continue
        c = t["pt"][r[8]][3] if r[8] >= 0 else 0; veg = r[3] == ma and r[4] in vg; m = "%02d" % (r[1] // 10 ** 6 % 100); u = um[(a, f"{c}{r[2]}{m}{'v' if veg else 'o'}")]; u[0] += 1; u[1] += r[5]; u[2] += r[6]; u[3] += r[7]
        if c:
            for f in "a" + "p" * (r[2] == "P") + "v" * veg + "w" * (r[2] == "P" and veg): esp[f"{c}{f}{m}"] += 1; esp[f"{c}{f.upper()}{m}"] += sum(r[5:8])
    for x in t["pt"]:
        if ids.get(x[4], ("",))[0] != a or ids[x[4]][1] != x[3]: E.append(f"{a}: atendimento no ativo {x[0]} com trecho ou classe de outro lugar")
ve("chaves diferentes entre tmae.json e tm/", 0, sum(1 for k in set(pn) | set(um) if k[0] and pn[k] != um[k])); ve("atendimentos: tmae.json x total do ano", sum(v[0] for v in pn.values()), TM["anos"][str(TM["ano"])][0])
for z, nome in ((14, "de perto"), (6, "de longe")):
    mt = collections.Counter()
    for c, _, at in pmtiles("tmae.pmtiles", z):
        if (c == "tm0") == (z == 6):
            for k, v in at.items():
                if k != "a": mt[k] += v
    ve(f"mapa {nome} x um a um, atendimentos e minutos", 0, sum(abs(mt[k] - esp[k]) for k in set(mt) | set(esp)))
print("== linhas do mapa"); cl = {}
for c, i, at in pmtiles("rede.pmtiles", 14):
    if c == "mt" and i in ids and (ids[i][0] != at["a"] or ids[i][1] != at["c"] or at.get("n", ids[i][2]) != ids[i][2]): cl[i] = at
    elif c == "mt" and i not in ids: cl[i] = at
ve("linhas com classe, alimentador ou nome diferente do painel", 0, len(cl))
for q in ("criada", "pendente"): ve("OS de faixa %s: alimentadores x estado, metros" % q, sum(sum(J(f"al/{a}.json")["ab"][q]) for a in als), sum(R["abertas"][q]), 400)
print("== toda OS que tem km na rede aparece em algum trecho"); st = [0, 0]
for a in als:
    st[0] += sum(1 for o in J(f"al/{a}.json")["os"] if (o[5] or 0) > 0 and not o[14][0])
    st[1] += sum(1 for r in J(f"sv/{a}.json")["ins"] if sum(r[4]) > 0 and not r[7]) if os.path.exists(os.path.join(D, "sv", a + ".json")) else 0
MU = J("mun.json"); q = lambda f: sum(f(x) for m in MU.values() for x in m.values()); print("== municípios somados x estado")
for c in range(3): ve(f"T{c + 1}, km dos municípios", q(lambda x: x["m"][c]) / 1000, R["km"][c] / 1000, 25); ve(f"T{c + 1} com limpeza, km dos municípios", q(lambda x: sum(v[c] for k, v in x["faixa"].items() if int(k))) / 1000, sum(v[c] for k, v in R["faixa"].items() if int(k)) / 1000, 25)
ve("NAE com lugar", q(lambda x: sum(v[0] for v in x["nae"].values())), sum(ct["nae"].values()) - nl["nae"], 5); ve("manutenção com lugar", q(lambda x: sum(x["man"].values())), sum(ct["man"].values()) - nl["man"], 60); ve("NAE nos trechos, para a cor", sum(sum(n[2][1::3]) for n in J("nae.json")), sum(v for k, v in ct["nae"].items() if k[0] != "0"))
ve("OS de faixa com km e sem trecho", 0, st[0]); ve("inspeções com km e sem trecho", 0, st[1])
print("== DEC e FEC da vegetação x o que a empresa calcula na própria Crítica (passos que valem, sem baixa tensão)")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "gera")); import csv, glob, gis as G, critica as N; I_ = J("indicadores.json"); emp, vis = [0, 0], set()
for f in glob.glob(os.path.join(G.local("critica"), "Critica-CHEIO_*-%s.txt" % I_["ano"])):
    with open(f, encoding="cp1252", errors="replace", newline="") as h:
        r = csv.reader(h, delimiter=";", quoting=csv.QUOTE_NONE); K = {c.strip(): i for i, c in enumerate(next(r))}; g = lambda x, c: x[K[c]].strip()
        for x in r:
            if len(x) < 60 or "MEIO AMBIENTE" not in G.sem_acento(g(x, "DES_CAUSA_INTER_CAU")) or not N.VEG.match(G.sem_acento(g(x, "DES_SUB_CAUSA_INTER_SCR"))) or "BT" in g(x, "DES_ORIG_ORI"): continue
            k = tuple(x)
            if k not in vis: vis.add(k); emp = [e + (N.num(g(x, "QTD_%s_ETO" % q)) if N.num(g(x, "QTD_%s_CONJ" % q)) > 0 else 0) for e, q in zip(emp, ("IDEC", "IFEC"))]
for i, q in enumerate(("DEC", "FEC")): t = sum(v[4 + i] for a in I_["al"].values() for v in a["nae"].values()) / I_["cons"]["to"] * 1000; ve(q + " do estado x 1.000", t, emp[i] * 1000, .03 * emp[i] * 1000)
print("\n== prioridade da limpeza, refeita por outro caminho: ocorrências uma a uma e a data em que metade do trecho ficou limpa")
P_ = J("prioridade.json"); a1 = a2 = d1 = d2 = 0; ruim = []
for a in als:
    d, s = J("al/%s.json" % a), J("sv/%s.json" % a) if os.path.exists(os.path.join(D, "sv", a + ".json")) else dict(pt=[], nae=[]); L_ = {r[0]: r for r in P_["al"].get(a, [])}; oc = collections.defaultdict(list)
    for r in s["nae"]:
        if s["pt"][r[9]][4] and P_["de"] < r[1] // 10000 <= P_["ate"]: oc[s["pt"][r[9]][4]].append((r[1] // 10000, r[6]))
    a1 += sum(len(v) for v in oc.values()); a2 += sum(r[15] for r in L_.values())
    for t in d["tr"]:
        r = L_.get(t[0]); limpo = lambda k0: sum(m for k, m in t[9].items() if int(k) >= k0)
        if not r:
            if t[2] == 1 or oc.get(t[0]): ruim.append((a, t[1], "fora da lista"))
            continue
        if not (limpo(r[14]) >= .5 * t[6] - 1 and limpo(r[14] + 1) < .5 * t[6] if r[14] else limpo(1) < .5 * t[6]): ruim.append((a, t[1], "data da limpeza"))
        v = [x for x in oc.get(t[0], ()) if x[0] > r[13]]; d1 += sum(x[1] for x in v); d2 += r[9]
        if len(v) != r[8] or r[13] and r[13] <= P_["de"] or r[20] == 2 and any(x[0] >= r[14] for x in oc.get(t[0], ())) and r[14] > P_["de"]: ruim.append((a, t[1], "NAE depois da limpeza"))
ve("NAE em 12 meses nos trechos da fila", a2, a1); ve("DEC que conta na fila x 1.000", d2 * 1000, d1 * 1000, 5); ve("trechos com a conta diferente", len(ruim), 0); ve("T1 na fila", sum(1 for v in P_["al"].values() for r in v if r[2] == 1), sum(a[6][0] for a in R["als"])); print("  ", ruim[:6]) if ruim else None
if len(sys.argv) > 2:
    B = json.load(open(sys.argv[2], encoding="utf-8")); print("== base de origem contada direto x site")
    for n, (a, b) in B.items(): ve(n, a, b)
print("\nERRADOS: %d" % len(E)); [print("  -", e) for e in E[:25]]; sys.exit(1 if E else 0)
