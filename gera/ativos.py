"""Passo 7c - Ativos de cada alimentador (at/), para a gaveta de dados e o Ctrl+M, e a busca por número (busca/)."""
import collections, json, os, shutil
import gis as G
from os_rede import especiais


def no_vao(R, L):
    """Vão que alimenta cada trafo, regulador, capacitor ou reator; None a mais de 60 m da rede. L = [(número, alimentador, bloco, (x, y))]."""
    import numpy as np
    from scipy.spatial import cKDTree
    ns = list(R.adj); T = cKDTree(np.array([R.xy[n] for n in ns])); d, k = T.query(np.array([t[3] for t in L]), distance_upper_bound=60); o = []
    for (n, al, bl, xy), dd in zip(L, d):
        if dd > 60: o.append(None); continue
        nos = {ns[i] for i in T.query_ball_point(xy, dd + .05)}; ss = [x for q in nos for x in R.adj[q]]; em = lambda x: R.up[x] not in nos      # na chave aberta os dois alimentadores têm o mesmo ponto: vale o vão do bloco do trafo
        o.append(min(ss, key=lambda x: (not (bl and R.blo[x] == bl), R.al[x] != al, not em(x), x)))
    return o


def clientes(R, trafos, U):
    """Unidades consumidoras de cada trafo e, em cada trecho, as dele e as que ficam dele para a frente. Só a quantidade."""
    uc = collections.Counter(t for t in U.values() if isinstance(t, str)); dono, frente = [0] * R.N, [0] * R.N
    for t, s in zip(trafos, no_vao(R, [(t[1], t[2], t[3], t[5]) for t in trafos])):
        if s is not None: dono[s] += uc.get(t[1], 0)
    for s in reversed(R.ordem):
        frente[s] += dono[s]; p = R.pai[s]
        if p is not None: frente[p] += frente[s]
    o = [[0, 0] for _ in R.trechos]
    for s in range(R.N):
        t = R.trecho[s]; o[t][0] += dono[s]; p = R.pai[s]
        if p is None or R.trecho[p] != t: o[t][1] += frente[s]
    return uc, o


def tudo(R, A_, trafos, pasta, uc=None):
    """A chave fica no trecho que ela abre (João, 17/12), a mesma regra da manutenção e da NAE (os_rede.vao_do)."""
    os.makedirs(pasta + "/at", exist_ok=True)
    with open(os.path.join(G.RAIZ, "base", "municipios.json"), encoding="utf-8") as f: MU = json.load(f)
    A = collections.defaultdict(list); abre = {R.disp[s]: s for s in reversed(R.ordem) if R.disp[s]}; mu = lambda s: MU.get(R.mun[s], [""])[0]; F = {1: "Monofásico", 2: "Bifásico", 3: "Trifásico"}; fase = lambda s: F.get(len(set(R.fase[s].upper()) & set("ABC")), "")
    def poe(s, *x): A[R.al[s]].append([*x, R.trecho[s] + 1, fase(s), mu(s), int(R.urb[s])])
    for n, c in R.chave.items():
        ss = R.adj.get(c["no"], ()); s = abre.get(A_.nome.get(A_.certo(A_.sem0(n), c["al"]), n) if c["aberta"] else n)      # a chave antiga, aberta ao lado da nova, fica no trecho da nova, como na NAE e na manutenção
        cima = next((x for x in ss if R.al[x] in c["al"] and R.up[x] != c["no"]), None) if ss else None; s0 = cima if cima is not None else s if s is not None else ss[0] if ss else None
        if s0 is None: continue
        la, lo = G.utm_ll(*c["xy"]); k = "RL" if c["tipo"] == "RD" and n.startswith("79") else "RO" if c["tipo"] == "RD" else c["tipo"]; poe(s if s is not None else s0, n, k, "" if c["elo"] in ("0",) else str(c["elo"] or "").replace(".", ","), int(c["aberta"]), R.classe[s] if s is not None and R.age[s] and R.disp[s] == n else 0, round(la, 5), round(lo, 5))
    L = [(t[1], t[2], t[3], t[5], "TR", ("%g kVA" % t[4]).replace(".", ",") + (" particular" if t[6] != "Energisa" else "")) for t in trafos] + [(n, al, "", xy, tipo, "") for _, n, al, xy, tipo in especiais()]
    for (n, al, bl, xy, tipo, info), s in zip(L, no_vao(R, [x[:4] for x in L])):
        if s is None: continue
        la, lo = G.utm_ll(*xy); poe(s, n, tipo, info, 0, 0, round(la, 5), round(lo, 5))
        if tipo == "TR": A[R.al[s]][-1].append((uc or {}).get(n, 0))
    for t in R.trechos: A[t["al"]]                               # alimentador sem ativo também tem arquivo, vazio
    for al, L in A.items():
        with open(f"{pasta}/at/{al}.json", "w", encoding="utf-8") as f: json.dump(sorted(L, key=lambda x: x[0]), f, ensure_ascii=False, separators=(",", ":"))
    # código que já saiu do GIS e ainda tem serviço no mapa: a busca acha pelo lugar do serviço
    tem, velhos = {x[0].lstrip("0") for v in A.values() for x in v}, {}
    for al in sorted(A):
        if os.path.exists(f"{pasta}/sv/{al}.json"):
            with open(f"{pasta}/sv/{al}.json", encoding="utf-8") as f: S = json.load(f)
            for n, la, lo, c, t, *_ in S["pt"]:
                if la and t and n and str(n).isdigit() and str(n).lstrip("0") not in tem: velhos.setdefault((n, al), [n, "", "", 0, 0, la, lo, t])
    for (n, al), x in velhos.items(): A[al].append(x)
    # reguladores, capacitores, reatores e subestações: a busca lista pelo nome do tipo e acha a subestação pela sigla
    E = [[x[0], x[1], al, R.trechos[x[7] - 1]["nome"], x[5], x[6], x[7]] for al in sorted(A) for x in A[al] if x[1] in ("RG", "BC", "RT")] + [[s, "SE", "", G.bonito(n), *(round(v, 5) for v in G.utm_ll(x, y)), 0] for s, n, x, y in R.se]
    with open(pasta + "/especiais.json", "w", encoding="utf-8") as f: json.dump(E, f, ensure_ascii=False, separators=(",", ":"))
    busca(R, A, pasta); return {d: round(sum(os.path.getsize(f"{pasta}/{d}/{x}") for x in os.listdir(f"{pasta}/{d}")) / 1e6, 1) for d in ("at", "busca")}


def busca(R, A, pasta, cabe=2500):
    """Número do ativo -> onde está. Um arquivo por começo de número (mais comprido onde tem muito ativo); _.json diz quais existem."""
    shutil.rmtree(pasta + "/busca", ignore_errors=True); os.makedirs(pasta + "/busca"); P = collections.defaultdict(list); ks = []
    for al, L in A.items():
        for x in L: P[str(x[0])[:3]].append([x[0], x[1], al, R.trechos[x[7] - 1]["nome"], x[5], x[6], x[7]])
    fila = list(P.items())
    while fila:
        k, L = fila.pop()
        if len(L) <= cabe or len(k) > 8:
            ks.append(k)
            with open(f"{pasta}/busca/{k}.json", "w", encoding="utf-8") as f: json.dump(sorted(L, key=lambda x: x[0]), f, ensure_ascii=False, separators=(",", ":"))
            continue
        q = collections.defaultdict(list)
        for x in L: q[x[0][:len(k) + 1]].append(x)
        fila += q.items()
    with open(pasta + "/busca/_.json", "w") as f: json.dump(sorted(ks), f, separators=(",", ":"))
