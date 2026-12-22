"""Passo 7b - Serviços no mapa: pontos de manutenção, OS geradas por inspeção, NAE e queimadas, e o arquivo de cada alimentador.
Um ponto por ativo. De longe os pontos vizinhos se juntam e o número é a soma. As chaves dos números dizem o que cada um é:
manutenção 3D25 = classe 3, DCMD, 2025; gerada 3V = classe 3, vencida; NAE 3n07 = classe 3, julho."""
import collections, json, os, re
import gis as G, mapa as M, paineis as PA

DEP = {"DCMD": "D", "DEOP": "O", "DMSL": "S"}; SIT = {"vencida": "V", "a fazer": "P", "no prazo": "E", "fora do prazo": "F", "sem prazo": "S"}

SIGLA = set("MT BT AT RD RDR RDU LD LT SE LM LV LE EED LDAT SIGFI TAP NR ETO MC MP DMSL PCB´S KV DJ RR NS".split())
AC = dict(ARVORE="árvore", SUBSTITUICAO="substituição", MANUTENCAO="manutenção", INSTALACAO="instalação", CONEXAO="conexão", PENDENCIA="pendência", FORCA="força", MUTUO="mútuo", RELE="relé", NOTIFICACAO="notificação", CONSTRUCAO="construção", INSPECAO="inspeção", MEDIO="médio", TERMOGRAFICA="termográfica", DISTR="distribuição", A="a")


def servico(t):
    """'MC - CRUZETA' e 'Mc - cruzeta' são o mesmo serviço: um nome só, com acento e a sigla em maiúscula."""
    o = []
    for w in re.findall(r"[^\W\d_´]+(?:´S)?|.", re.sub(r"(?<=\w)/ ", "/", " ".join(str(t or "").split()))): k = G.sem_acento(w).replace("Ç", "C") if w.isalpha() else w.upper(); o.append(w.upper() if k in SIGLA or w.upper() in SIGLA else AC.get(k, w.lower()) if w.isalpha() else w)
    x = "".join(o); m = re.match(r"((?:MC|MP|DMSL) *-? *)?(.*)", x); a, b = m.groups(); return (a or "") + b[:1].upper() + b[1:]


def ponto(R, n):
    la, lo = G.utm_ll(*R.xy[n]); return round(la, 5), round(lo, 5)


def agrupa(P, z, por_al, cel=46):
    """Junta os pontos da mesma casa (46 pixels). O símbolo fica no ativo que tem mais serviço, nunca no vazio."""
    e = (1 << z) * 512 / cel; g = {}
    for x, y, al, k, n in P:
        c = (int(x * e), int(y * e), al if por_al else 0); o = g.get(c)
        if o is None: g[c] = [x, y, al, dict(k), n]; continue
        if n > o[4]: o[0], o[1], o[4] = x, y, n
        for a, v in k.items(): o[3][a] = o[3].get(a, 0) + v
    return g.values()


def separa(P, z, raio=64):
    """De longe: junta quem está a menos de 64 pixels do ponto com mais serviço, para um número nunca cair em cima do outro."""
    e = (1 << z) * 512 / raio; casa, C = {}, []
    for x, y, al, k, n in sorted(P, key=lambda p: (-p[4], p[0], p[1])):
        a, b = int(x * e), int(y * e); o = min((c for i in (-1, 0, 1) for j in (-1, 0, 1) for c in casa.get((a + i, b + j), ())), key=lambda c: (c[0] - x) ** 2 + (c[1] - y) ** 2, default=None)
        if o is None or (o[0] - x) ** 2 + (o[1] - y) ** 2 > 1 / e ** 2: o = [x, y, al, {}, n]; C.append(o); casa.setdefault((a, b), []).append(o)
        for q, v in k.items(): o[3][q] = o[3].get(q, 0) + v
    return C


def camada_pontos(pts, de=5, peso=lambda k: sum(k.values())):
    """pts {(nó, alimentador): {chave: n}} em graus. Devolve a camada por alimentador e a geral (só de longe)."""
    P = [(*M.merc(*q), al, k, peso(k)) for (q, al), k in pts.items()]; t, t0 = collections.defaultdict(list), collections.defaultdict(list)
    for z in range(de, M.ZMAX + 1):
        for alvo, por_al, L in ((t, True, agrupa(P, z, True) if z < M.ZMAX else ([x, y, al, k, n] for x, y, al, k, n in P)), (t0, False, separa(P, z) if z < 11 else ())):
            for x, y, al, k, _ in L:
                X, Y = x * (1 << z), y * (1 << z); zz = lambda n: M.vi(n << 1)
                alvo[(z, int(X), int(Y))].append((None, {**({"a": al} if por_al else {}), **k}, b"\x09" + zz(int(X % 1 * M.EXT)) + zz(int(Y % 1 * M.EXT)), 1))
    return t, t0


def pontas(R, o):
    """Onde a inspeção começa e em que chaves ela termina."""
    v = set(o["vaos"]); s0 = min(v, key=lambda s: R.dist[s]); f = []
    for s in v:
        if any(c not in v for c in R.filhos[s]): f.append(R.n2[s] if R.up[s] == R.n1[s] else R.n1[s])
    return [ponto(R, R.up[s0])] + [ponto(R, n) for n in dict.fromkeys(f)][:12]


def tudo(R, IN, ULTI, GE, MA, NA, QU, pasta, ano=None):
    os.makedirs(pasta + "/sv", exist_ok=True); S = collections.defaultdict(lambda: dict(pt=[], ins=[], ger=[], man=[], nae=[])); ip, res = {}, dict(ins={}, man=collections.Counter(), ger=collections.Counter(), nae=collections.Counter())
    rede = set(R.al); of = G.oficial(R); tm, tg, tn = ({} for _ in range(3)); d8 = lambda d: d.year * 10000 + d.month * 100 + d.day if d else 0; esq = []; ie = {}
    MU = PA.cadastro(R)[1]; mun = lambda no: next((MU[R.mun[s]][0] for s in R.adj.get(no, ()) if R.mun[s] in MU), "") if no is not None else ""
    def pt(al, ativo, no, t):
        k = (al, ativo, no, t); L = S[al]["pt"]
        if k not in ip: ip[k] = len(L); L.append([of(ativo), *(ponto(R, no) if no is not None else (0, 0)), R.trechos[t]["classe"] if t is not None else 0, t + 1 if t is not None else 0, mun(no)])
        return ip[k]
    def tipo(x):
        x = servico(x)
        if x not in ie: ie[x] = len(esq); esq.append(x)
        return ie[x]
    def soma(tt, no, al, ch):
        if no is None: return
        k = tt.setdefault((ponto(R, no), al), {}); k[ch] = k.get(ch, 0) + 1
    dono = {}
    for o in sorted((o for o in IN if o["dia"]), key=lambda o: (o["dia"], o["os"])):
        for s in o["vaos"]: dono.setdefault((o["dia"].year, s), o["os"])      # vão inspecionado duas vezes no ano conta na primeira
    for i, o in enumerate(IN):                                    # inspeções: de quem é o vão, senão do alimentador da OS
        als = {R.al[s] for s in o["vaos"]} or {o["al"]}
        for al in als:
            v = [s for s in o["vaos"] if R.al[s] == al]; k = collections.Counter(); tr = collections.Counter()
            for s in v: k[R.classe[s]] += R.m[s]; tr[R.trecho[s] + 1] += R.m[s]
            S[al]["ins"].append([o["os"], tipo(o["tipo"]), d8(o["dia"]), d8(o["criada"]), [round(k[c]) for c in (1, 2, 3)], of(o["ini"]), pontas(R, dict(vaos=v)) if v and o["insp"] else [], PA.vale(R, collections.Counter({t - 1: v for t, v in tr.items()})), o["como"] if not v or o["como"] == "alimentador inteiro" else "", [round(sum(R.m[s] for s in v if R.classe[s] == c and o["dia"] and dono[o["dia"].year, s] == o["os"])) for c in (1, 2, 3)]])
    for o in GE:
        s = o["vao"]; al = R.al[s] if s is not None else o["al"]; no = o["no"]; t = R.trecho[s] if s is not None else None; c = R.classe[s] if s is not None else 0
        rd = al in rede; S[al]["ger"].append([o["os"], tipo(o["tipo"]), SIT[o["sit"]], d8(o["dia"]), d8(o["lim"]), IN[o["insp"]]["os"], d8(IN[o["insp"]]["dia"]), pt(al, o["el"], no, t)]); res["ger"]["%d%s" % (c, SIT[o["sit"]])] += rd; soma(tg, no, al, "%d%s" % (c, SIT[o["sit"]]))
    for num, tp, dep, dia, al0, s, no, el in MA:
        al = R.al[s] if s is not None else al0; t = R.trecho[s] if s is not None else None; c = R.classe[s] if s is not None else 0; ch = "%d%s%02d" % (c, DEP[dep], dia.year % 100)
        S[al]["man"].append([num, tipo(tp), DEP[dep], d8(dia), pt(al, el, no, t)]); res["man"][ch] += al in rede; soma(tm, no, al, ch)
    for o in NA:
        if o["bt"]: continue
        t = o["trecho"]; al = R.trechos[t]["al"] if t is not None else o["al"]; c = R.trechos[t]["classe"] if t is not None else 0; ch = "%dn%s" % (c, o["mes"][4:])
        S[al]["nae"].append([o["id"], int(o["ini"].strftime("%Y%m%d%H%M")), o["tipo"], servico(o["sub"]), o["cons"], o["chi"], o["dec"], o["fec"], o["dur"], pt(al, o["ativo"], o["no"], t), o["al"] if o["al"] != al else "", o["chv"], o["civ"]])
        if ano is None or o["ini"].year == ano:                   # x = expurgada: não conta no DEC nem no FEC. É parte das n, não soma com elas
            res["nae"][ch] += al in rede; soma(tn, o["no"], al, ch)
            if not o["dec"] and not o["fec"]: res["nae"][ch.replace("n", "x")] += al in rede; soma(tn, o["no"], al, ch.replace("n", "x"))
    k = collections.defaultdict(lambda: [0, 0, 0])
    for s in range(R.N): k[IN[ULTI[s]]["dia"].year if ULTI[s] is not None else 0][R.classe[s] - 1] += R.m[s]
    res["ins"] = {str(a): [round(x) for x in v] for a, v in k.items()}; T = {}
    for nome, tt in (("man", tm), ("ger", tg), ("nae", tn)): T[nome], T[nome + "0"] = camada_pontos(tt, peso=lambda k: sum(v for q, v in k.items() if q[1] != "x"))
    tam = M.fecha(pasta + "/serv.pmtiles", T)
    fora = {q: sum(len(x[q]) for al, x in S.items() if al not in rede) for q in ("ins", "man", "ger", "nae")}      # OS de subestação ou de alimentador que não existe na rede
    for al in rede:
        x = S[al]                                                 # todo alimentador tem o seu arquivo, mesmo sem serviço
        for q in ("ins", "man", "ger", "nae"): x[q].sort(key=lambda r: -max(v for v in r[1:5] if isinstance(v, int) and v > 9999) if any(isinstance(v, int) and v > 9999 for v in r[1:5]) else 0)
        with open(f"{pasta}/sv/{al}.json", "w", encoding="utf-8") as f: json.dump(x, f, ensure_ascii=False, separators=(",", ":"))
    with open(pasta + "/queimadas.json", "w", encoding="utf-8") as f: json.dump(QU, f, ensure_ascii=False, separators=(",", ":"))
    with open(pasta + "/servicos.json", "w", encoding="utf-8") as f: json.dump(dict(tipos=esq, ins=res["ins"], man=dict(res["man"]), ger=dict(res["ger"]), nae=dict(res["nae"]), fora=fora), f, ensure_ascii=False, separators=(",", ":"))
    return tam, len(tm), len(tg), len(tn), len(S)


def queimadas(R, incendios, focos, perto=100):
    """Só as ocorrências de incêndio do BI do DEOP e os focos de satélite a até 100 m da rede."""
    import glob
    from scipy.spatial import cKDTree
    import numpy as np
    pt = [(G.ll_utm(*q), s) for s in range(R.N) for q in (R.geo[s][0], R.geo[s][len(R.geo[s]) // 2], R.geo[s][-1])]; T = cKDTree(np.array([p for p, _ in pt])); onde = lambda la, lo: T.query(G.ll_utm(la, lo)); Q = dict(inc=[], foco=[]); MU = PA.cadastro(R)[1]; bom = lambda t: MU.get(G.sem_acento(t), [str(t or "").title()])[0]
    with open(incendios, encoding="utf-8") as f: J = json.load(f)
    for o in J["ocorrencias"]:
        la, lo = o.get("la"), o.get("lo"); s = pt[onde(la, lo)[1]][1] if la else None
        Q["inc"].append([o["n"], o["data"], bom(o["mun"]), o.get("tam", ""), o.get("cli") or 0, {"SIM": "sim", "NAO": "não"}.get(o.get("cabo"), ""), o.get("tr", ""), R.al[s] if s is not None else o.get("al", ""), R.trecho[s] + 1 if s is not None else 0, R.classe[s] if s is not None else 0, la or 0, lo or 0])
    vis = set()
    for f in glob.glob(focos + "/*.json"):
        with open(f, encoding="utf-8") as h: J = json.load(h)
        for x in J["focos"]:
            if x[4] > perto or (x[0], x[1], x[2]) in vis: continue
            vis.add((x[0], x[1], x[2])); s = pt[onde(x[0], x[1])[1]][1]; Q["foco"].append([x[2], x[3], x[4], R.al[s], R.trecho[s] + 1, R.classe[s], x[0], x[1]])
    Q["foco"].sort(reverse=True); return Q
