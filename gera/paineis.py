"""Passo 7 - Painéis: o que a tela mostra ao lado do mapa. Tudo sai das mesmas tabelas do mapa, sem conta própria."""
import collections, json, os
import gis as G

grava = lambda arq, o: open(arq, "w", encoding="utf-8").write(json.dumps(o, ensure_ascii=False, separators=(",", ":")))


def cadastro(R):
    """Subestação, polo e regional de cada alimentador. O polo é o do município onde ele tem mais rede."""
    with open(os.path.join(G.RAIZ, "base", "municipios.json"), encoding="utf-8") as f: MU = json.load(f)
    nome = {s[0]: "SE " + G.bonito(s[1]) for s in R.se}; m = collections.defaultdict(collections.Counter)
    for s in range(R.N): m[R.al[s]][R.mun[s]] += R.m[s]
    o = {}
    for a, c in m.items():
        q = next((MU[k] for k, _ in c.most_common() if k in MU), None); sg = R.se_al.get(a); o[a] = dict(se=nome.get(sg) or sg or "", polo=q[1] if q else "", reg=q[2] if q else "", mun=[MU[k][0] for k, v in c.most_common() if k in MU and v > 50])
    return o, MU


def tudo(R, FX, ULT, pasta, bases, bt=None, IN=(), ULTI=None):
    os.makedirs(pasta + "/al", exist_ok=True); CAD, MU = cadastro(R); T = R.trechos; por = collections.defaultdict(list); osal = collections.defaultdict(set); fx = collections.defaultdict(collections.Counter); est = collections.defaultdict(lambda: [0, 0, 0]); bb = {}; fi = collections.defaultdict(collections.Counter)
    for t, x in enumerate(T): por[x["al"]].append(t)
    for i, o in enumerate(FX):
        for a in {R.al[s] for s in o["vaos"]} or {o["al"]}: osal[a].add(i)
    ano = lambda s: FX[ULT[s]]["dia"].year if ULT[s] is not None else 0
    for s in range(R.N):
        o = ULT[s]; d = FX[o]["dia"].year * 100 + FX[o]["dia"].month if o is not None else 0; fx[R.trecho[s]][d] += R.m[s]; fi[R.trecho[s]][IN[ULTI[s]]["dia"].year if ULTI and ULTI[s] is not None else 0] += R.m[s]; est[d][R.classe[s] - 1] += R.m[s]; b = bb.setdefault(R.al[s], [90, 180, -90, -180])
        for la, lo in (R.geo[s][0], R.geo[s][-1]): b[0] = min(b[0], la); b[1] = min(b[1], lo); b[2] = max(b[2], la); b[3] = max(b[3], lo)
    als = []
    for a, ts in sorted(por.items()):
        ts.sort(key=lambda t: (T[t]["classe"], T[t]["dist"])); km, n = [0, 0, 0], [0, 0, 0]
        for t in ts: km[T[t]["classe"] - 1] += T[t]["m"]; n[T[t]["classe"] - 1] += 1
        c = CAD[a]; als.append([a, c["se"], c["polo"], c["reg"], [round(v, 4) for v in bb[a]], [round(v) for v in km], n, round((bt or {}).get(a, 0))])
        tr = [[t + 1, T[t]["nome"], T[t]["classe"], T[t]["ini"], T[t]["fim"][:8], len(T[t]["fim"]), round(T[t]["m"]), T[t]["fases"], [MU[m][0] for m in T[t]["mun"] if m in MU][:4], {str(d): round(m) for d, m in sorted(fx[t].items(), reverse=True)}, T[t]["cima"], meio(R, T[t]["vaos"]), {str(k): round(m) for k, m in fi[t].items() if k}] for t in ts]
        L = sorted((FX[i] for i in osal[a]), key=lambda o: str(o["dia"] or o["criada"] or ""), reverse=True)
        grava(f"{pasta}/al/{a}.json", dict(al=a, **c, tr=tr, os=[[o["os"], o["sit"], str(o["dia"] or ""), str(o["criada"] or ""), o["km"], o["km_rede"], o["como"], o["ini"], o["fim"], [o["m"].get(k, 0) for k in (1, 2, 3)], o["av"], o["parcial"], o["mae"], centro(R, o), onde(R, o, a)] for o in L]))
    q = collections.Counter()
    for s, m in zip(R.classe, R.m): q[s] += m
    grava(pasta + "/resumo.json", dict(bases=bases, km=[round(q[k]) for k in (1, 2, 3)], bt=round(sum((bt or {}).values())), faixa={str(d): [round(v) for v in w] for d, w in sorted(est.items(), reverse=True)}, als=als,
                                       regras=dict(prazo=bases.pop("_prazo"), avisa=bases.pop("_avisa"))))
    busca(R, pasta); return len(als)


def meio(R, v):
    """Ponto no meio do trecho, em cima da linha, para o nome dele."""
    s = sorted(v, key=lambda s: R.dist[s])[len(v) // 2]; g = R.geo[s][len(R.geo[s]) // 2]; return [round(g[0], 5), round(g[1], 5)]


def onde(R, o, al):
    """Trechos que a OS atendeu neste alimentador, do maior para o menor, e o tamanho total deles."""
    k = collections.Counter()
    for s in o["vaos"]:
        if R.al[s] == al: k[R.trecho[s]] += R.m[s]
    m = [t for t, v in k.most_common() if v > 100 or len(k) == 1]; return [[t + 1 for t in m[:12]], round(sum(R.trechos[t]["m"] for t in m))]


def centro(R, o):
    if not o["vaos"]: return None
    g = R.geo[o["vaos"][len(o["vaos"]) // 2]]; return [round(g[0][0], 5), round(g[0][1], 5)]


def busca(R, pasta):
    """Número da chave -> onde está. Um arquivo por começo de número, para baixar só o pedaço que a pessoa digitou."""
    P = collections.defaultdict(list); os.makedirs(pasta + "/busca", exist_ok=True); tr = {}
    for s in R.ordem:
        if R.disp[s] and R.disp[s] not in tr: tr[R.disp[s]] = s
    for n, c in R.chave.items():
        la, lo = G.utm_ll(*c["xy"]); ss = R.adj.get(c["no"], ()); s = tr.get(n) if tr.get(n) is not None else ss[0] if ss else None
        if s is not None: P[n[:3]].append([n, c["tipo"], R.al[s], R.trechos[R.trecho[s]]["nome"], round(la, 5), round(lo, 5), R.trecho[s] + 1])
    for k, L in P.items(): grava(f"{pasta}/busca/{k}.json", L)
