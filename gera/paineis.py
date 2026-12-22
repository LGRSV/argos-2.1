"""Passo 7 - Painéis: o que a tela mostra ao lado do mapa. Tudo sai das mesmas tabelas do mapa, sem conta própria."""
import collections, json, os
import gis as G

grava = lambda arq, o: open(arq, "w", encoding="utf-8").write(json.dumps(o, ensure_ascii=False, separators=(",", ":")))


def cadastro(R):
    """Subestação, polo e regional de cada alimentador. O polo é o do município onde ele tem mais rede."""
    with open(os.path.join(G.RAIZ, "base", "municipios.json"), encoding="utf-8") as f: MU = json.load(f)
    with open(os.path.join(G.RAIZ, "base", "fontes.json"), encoding="utf-8") as f: F = json.load(f)                # "vem": de onde chega a energia de quem não sai de subestação do cadastro (nome da base do TMAE)
    nome = {s[0]: "SE " + G.bonito(s[1]) for s in R.se}; m = collections.defaultdict(collections.Counter)
    for s in range(R.N): m[R.al[s]][R.mun[s]] += R.m[s]
    o = {}
    for a, c in m.items():
        q = next((MU[k] for k, _ in c.most_common() if k in MU and MU[k][1]), None); sg = R.se_al.get(a); o[a] = dict(se=nome.get(sg) or sg or (F.get(a) or {}).get("vem") or "Sem subestação no GIS", polo=q[1] if q else "", reg=q[2] if q else "", mun=[MU[k][0] for k, v in c.most_common() if k in MU and v > 50])
    return o, MU


def tudo(R, FX, ULT, pasta, bases, bt=None, IN=(), ULTI=None, ram=None, cli=None):
    os.makedirs(pasta + "/al", exist_ok=True); CAD, MU = cadastro(R); of = G.oficial(R); T = R.trechos; por = collections.defaultdict(list); osal = collections.defaultdict(set); fx = collections.defaultdict(collections.Counter); est = collections.defaultdict(lambda: [0, 0, 0]); bb = {}; fi = collections.defaultdict(collections.Counter)
    for t, x in enumerate(T): por[x["al"]].append(t)
    for i, o in enumerate(FX):
        for a in {R.al[s] for s in o["vaos"]} or {o["al"]}: osal[a].add(i)
    novos, rep = repetidas(R, FX); AB = abertas(R, FX); urb, tro = collections.Counter(), collections.Counter()
    for s in range(R.N):
        if R.urb[s]: urb[R.trecho[s]] += R.m[s]
        if R.uso[s] == "Tronco": tro[R.trecho[s]] += R.m[s]
    for s in range(R.N):
        o = ULT[s]; d = int(FX[o]["dia"].strftime("%Y%m%d")) if o is not None else 0; fx[R.trecho[s]][d] += R.m[s]; fi[R.trecho[s]][int(IN[ULTI[s]]["dia"].strftime("%Y%m%d")) if ULTI and ULTI[s] is not None else 0] += R.m[s]; est[d][R.classe[s] - 1] += R.m[s]; b = bb.setdefault(R.al[s], [90, 180, -90, -180])
        for la, lo in (R.geo[s][0], R.geo[s][-1]): b[0] = min(b[0], la); b[1] = min(b[1], lo); b[2] = max(b[2], la); b[3] = max(b[3], lo)
    als = []; cb = cobertura(R, FX, ULT, bases["os"]); filhas = collections.Counter(o["mae"] for o in FX if o["mae"] and o["dia"])      # parcial já feita dentro da OS principal
    for a, ts in sorted(por.items()):
        ts.sort(key=lambda t: (T[t]["classe"], T[t]["dist"])); km, n = [0, 0, 0], [0, 0, 0]
        for t in ts: km[T[t]["classe"] - 1] += T[t]["m"]; n[T[t]["classe"] - 1] += 1
        c = CAD[a]; als.append([a, c["se"], c["polo"], c["reg"], [round(v, 4) for v in bb[a]], [round(v) for v in km], n, round((bt or {}).get(a, 0)), round((ram or {}).get(a, 0))])
        tr = [[t + 1, T[t]["nome"], T[t]["classe"], T[t]["ini"], T[t]["fim"][:8], len(T[t]["fim"]), round(T[t]["m"]), T[t]["fases"], [MU[m][0] for m in T[t]["mun"] if m in MU], {str(d): round(m) for d, m in sorted(fx[t].items(), reverse=True)}, T[t]["cima"], meio(R, T[t]["vaos"]), {str(k): round(m) for k, m in fi[t].items() if k}, [*(cli[t] if cli else (0, 0)), round(urb[t]), round(tro[t])], *((R.chave[T[t]["ini"]]["tipo"], str(R.elo.get(T[t]["ini"], "") or "")) if T[t]["ini"] in R.chave else ("", ""))] for t in ts]
        L = sorted((FX[i] for i in osal[a]), key=lambda o: str(o["dia"] or o["criada"] or ""), reverse=True)
        grava(f"{pasta}/al/{a}.json", dict(al=a, **c, tr=tr, ab={q: [round(m) for m in w] for q, w in AB[a].items()}, os=[[o["os"], o["sit"], str(o["dia"] or ""), str(o["criada"] or ""), o["km"], o["km_rede"], o["como"], of(o["ini"]), of(o["fim"]), daqui(R, o, a), o["av"], o["parcial"], o["mae"], centro(R, o), onde(R, o, a), novos.get((o["os"], a), [0, 0, 0]), rep.get(o["os"]), filhas.get(o["os"], 0)] for o in L], cob=[round(v) for v in cb[a]]))
    q = collections.Counter()
    for s, m in zip(R.classe, R.m): q[s] += m
    grava(pasta + "/resumo.json", dict(bases=bases, km=[round(q[k]) for k in (1, 2, 3)], abertas={q: [round(sum(w[q][i] for w in AB.values())) for i in range(3)] for q in ("criada", "pendente")}, bt=round(sum((bt or {}).values())), ramal=round(sum((ram or {}).values())), faixa={str(d): [round(v) for v in w] for d, w in sorted(est.items(), reverse=True)}, als=als,
                                       regras=dict(prazo=bases.pop("_prazo"), avisa=bases.pop("_avisa"))))
    return len(als)


def cobertura(R, FX, ULT, ref, meses=36):
    """Taxa de cobertura do T1 de faixa, por alimentador: metros de T1 rural com OS de faixa das 8 equipes nos últimos 36 meses, e metros de T1 rural.
    O terceiro número é a mesma conta só com as OS que dizem o ativo inicial e o final (ou o fim do ramal)."""
    a, m, d = (int(x) for x in ref.split("-")); k = a * 12 + m - 1 - meses; de = "%04d-%02d-%02d" % (k // 12, k % 12 + 1, d); o = collections.defaultdict(lambda: [0, 0, 0]); certa = set()
    for i, x in enumerate(FX):
        if x["sit"] == "feita" and str(x["dia"]) >= de and x["como"].startswith("do ativo inicial"): certa.update(x["vaos"])
    for s in range(R.N):
        if R.classe[s] == 1 and not R.urb[s]:
            q = o[R.al[s]]; q[1] += R.m[s]
            if ULT[s] is not None and str(FX[ULT[s]]["dia"]) >= de: q[0] += R.m[s]
            if s in certa: q[2] += R.m[s]
    return o


def daqui(R, o, al):
    """Metros que a OS fez neste alimentador, por classe. OS que passa por dois alimentadores tem uma parte em cada um."""
    k = collections.Counter()
    for s in o["vaos"]:
        if R.al[s] == al: k[R.classe[s]] += R.m[s]
    return [round(k[c]) for c in (1, 2, 3)]


def meio(R, v):
    """Ponto no meio do trecho, em cima da linha, para o nome dele."""
    s = sorted(v, key=lambda s: R.dist[s])[len(v) // 2]; g = R.geo[s][len(R.geo[s]) // 2]; return [round(g[0], 5), round(g[1], 5)]


def onde(R, o, al):
    """Trechos que a OS atendeu neste alimentador, do maior para o menor, o tamanho total deles e quanto dele a OS fez."""
    k = collections.Counter()
    for s in o["vaos"]:
        if R.al[s] == al: k[R.trecho[s]] += R.m[s]
    L = vale(R, k); return [L, round(sum(R.trechos[t - 1]["m"] for t in L)), round(sum(k[t - 1] for t in L))]


def vale(R, k):
    """Trechos que a OS atendeu de verdade, do maior para o menor: 10% do trecho ou 300 m, o mesmo corte da data e da situação dele na tela
    (selecao.js, conta). OS pequena não passa desse corte em lugar nenhum: conta onde está, no trecho em que mais fez e nos que têm pelo menos metade disso."""
    L = k.most_common(); return [t + 1 for t, v in L if v > min(300, .1 * R.trechos[t]["m"]) or v >= L[0][1] / 2 > 0]


def repetidas(R, FX):
    """Duas OS no mesmo lugar e no mesmo ano (ou as duas criadas, ou as duas pendentes): os metros valem só na primeira. Devolve os metros novos de cada OS em cada alimentador, por classe, e de que OS são os repetidos."""
    dono, novos, rep = {}, {}, {}
    for o in sorted(FX, key=lambda o: (str(o["dia"] or "9999"), o["os"])):
        k, r = collections.defaultdict(collections.Counter), collections.Counter()
        for s in o["vaos"]:
            d = dono.setdefault((o["dia"].year if o["sit"] == "feita" else o["sit"], s), o["os"])
            if d == o["os"]: k[R.al[s]][R.classe[s]] += R.m[s]
            else: r[d] += R.m[s]
        for a, q in k.items(): novos[o["os"], a] = [round(q[c]) for c in (1, 2, 3)]
        if r and sum(r.values()) > 500: rep[o["os"]] = [r.most_common(1)[0][0], round(sum(r.values()))]
    return novos, rep


def abertas(R, FX):
    """Metros das OS de faixa ainda não feitas em cada alimentador, por situação e classe. Vão que está em duas OS conta uma vez."""
    k = collections.defaultdict(lambda: dict(criada=[0, 0, 0], pendente=[0, 0, 0]))
    for q in ("criada", "pendente"):
        for s in {s for o in FX if o["sit"] == q for s in o["vaos"]}: k[R.al[s]][q][R.classe[s] - 1] += R.m[s]
    return k


def centro(R, o):
    if not o["vaos"]: return None
    g = R.geo[o["vaos"][len(o["vaos"]) // 2]]; return [round(g[0][0], 5), round(g[0][1], 5)]
