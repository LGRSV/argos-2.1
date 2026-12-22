"""Passo 2 - Classe: T1, T2 ou T3 de cada vão, com o motivo. É o único lugar do ARGOS que calcula classe.
As regras estão em regras.json. O texto para leigo está em fluxograma/regras.js. Entra trabalho/rede.pkl, sai trabalho/classe.pkl."""
import collections, json, math, os, pickle, re, sys, time
import gis as G

VAZIO, PROT, PERTO_M, NA_M = ("", "0", "LAM"), ("FU", "IS"), 30.0, .003      # NA_M: a chave aberta liga os dois alimentadores no mesmo ponto; outro fio perto dela não é ligação


class Dados: pass


def le_rede():
    R = Dados()
    with open(os.path.join(G.local("trabalho"), "rede.pkl"), "rb") as f: R.__dict__.update(pickle.load(f))
    return R


def trafos():
    """Trafos do GIS: (código, número, alimentador, bloco, kVA, (x, y), dono, fases). Lido uma vez por base; depois vem do trabalho."""
    p, o = os.path.join(G.local("trabalho"), "trafos.pkl"), os.path.join(G.local("gis"), "rede_gsa_eto.gpkg")
    if os.path.exists(p) and os.path.getmtime(p) > os.path.getmtime(o):
        with open(p, "rb") as f: return pickle.load(f)
    L = []
    for i, n, al, b, q, dono, fase, g in G.base("rede_gsa_eto.gpkg").execute('select Id, Name, Alimentador, NAME_BLOCO, "Potência Nominal (kVA)", "Tipo de Proprietário", "Fase Primária", geom from transformadores where Estado<>\'Removed\''):
        try: k = float(str(q).replace(",", "."))
        except ValueError: k = 0.0
        if g: L.append((i, n or "", al or "", b or "", k, G.geom(g)[0][0], dono or "", fase or ""))
    with open(p, "wb") as f: pickle.dump(L, f, protocol=5)
    return L


def corrente(e):
    """Elo escrito no cadastro -> ampères. 05H é 0,5H sem a vírgula."""
    e = e[:-1].replace(",", "."); return float("0." + e[1:]) if re.fullmatch(r"0\d", e) else float(e)


def dentro(R, A):
    """Metros de cada vão dentro de cada área. O que cruza o contorno é medido de metro em metro."""
    import numpy as np
    P, Q = np.array([g[0] for g in R.geo]), np.array([g[-1] for g in R.geo]); a, b = A.varios(P), A.varios(Q); o = {int(s): {A.nomes[a[s]]: R.m[s]} for s in np.where((a >= 0) & (a == b))[0]}; mn, mx = np.minimum(P, Q), np.maximum(P, Q); toca = np.zeros(R.N, bool)
    for x in A.bb: toca |= (mx[:, 0] >= x[0]) & (mn[:, 0] <= x[2]) & (mx[:, 1] >= x[1]) & (mn[:, 1] <= x[3])
    S = [(s, p, q) for s in np.where(toca & ~((a >= 0) & (a == b)))[0] for p, q in zip(R.geo[s], R.geo[s][1:])]; dono = np.array([s for s, _, _ in S]); p, q = np.array([x[1] for x in S]), np.array([x[2] for x in S])
    tam = np.hypot(*(q - p).T); tot = np.bincount(dono, tam, R.N)[dono]; m = np.array(R.m)[dono] * tam / np.maximum(tot, 1e-12); n = np.maximum(1, np.ceil(m)).astype(int); i = np.repeat(np.arange(len(S)), n); f = (np.arange(len(i)) - np.repeat(np.cumsum(n) - n, n) + .5) / n[i]
    for s, k, x in zip(*(lambda k: (dono[i][k >= 0], k[k >= 0], (m / n)[i][k >= 0]))(A.varios(p[i] + (q - p)[i] * f[:, None]))): d = o.setdefault(int(s), {}); d[A.nomes[k]] = d.get(A.nomes[k], 0) + float(x)
    return o


def prepara(R, X):
    """O que não depende de escolha: fase, filhos, ordem do disjuntor para a ponta, dispositivo na entrada de cada vão."""
    N = R.N; R.mono = [len(set(f.upper()) & set("ABC")) < 2 for f in R.fase]; R.filhos = [[] for _ in range(N)]; R.raiz, R.ilha = [], []
    dj = {a: f[0] for a, f in R.fonte.items()}
    for s in range(N):
        if R.pai[s] is not None: R.filhos[R.pai[s]].append(s)
        else: (R.raiz if R.up[s] == dj.get(R.al[s]) else R.ilha).append(s)
    R.ordem, p = [], R.raiz + R.ilha
    while p: s = p.pop(); R.ordem.append(s); p.extend(R.filhos[s])
    elo = R.elo = {n: c["elo"].replace(" ", "").upper() for n, c in R.chave.items()}; pad = re.compile(X["elo_padrao"]); no = collections.defaultdict(list)
    for n, c in R.chave.items(): no[c["no"]].append(n)
    eh79 = lambda n: R.chave[n]["tipo"] == "RD" and n.startswith(X["religador_que_abre_t2"]); engl = lambda n: R.chave[n]["tipo"] == "FR" or R.chave[n]["tipo"] == "RD" and not n.startswith(X["religador_que_abre_t2"])
    prot = lambda n: engl(n) or R.chave[n]["tipo"] in PROT and bool(pad.match(elo[n]))
    R.efeito, R.disp = [None] * N, [None] * N                       # RL = religador 79; FU = proteção que pode abrir T3
    for s in range(N):
        u, b, p = R.up[s], R.blo[s], R.pai[s]; cs = no.get(u, ()); c = R.chave.get(b)
        if c and c["no"] != u and (p is None or R.blo[p] != b) and math.dist(R.xy[c["no"]], R.xy[u]) <= PERTO_M: cs = list(cs) + [b]     # religador na outra ponta do by-pass
        for n in cs:
            c = R.chave[n]
            if c["aberta"] or elo[n] == "LAM" and not engl(n) and c["tipo"] != "RD" or R.cabeca.get(n) == u and b != n: continue
            if eh79(n) and not R.mono[s]: R.efeito[s], R.disp[s] = "RL", n; break
            if R.efeito[s] is None and (prot(n) or eh79(n)): R.efeito[s], R.disp[s] = "FU", n
    # carga de trafo abaixo de cada vão, para saber se o elo aguenta
    kva = collections.Counter()
    for t in trafos():
        if t[3]: kva[t[3]] += t[4]
    ac, vis = [0.0] * N, set(); sub = [0.0] * N; R.tem_rl = bytearray(N)
    for s in R.ordem:
        if R.blo[s] and R.blo[s] not in vis: vis.add(R.blo[s]); ac[s] = kva.get(R.blo[s], 0.0)
    for s in reversed(R.ordem):
        sub[s] += R.m[s]; p = R.pai[s]
        if p is not None:
            ac[p] += ac[s]; sub[p] += sub[s]
            if R.efeito[s] == "RL" or R.tem_rl[s]: R.tem_rl[p] = 1
    R.kva_abaixo, R.carga = ac, {}
    for s in R.ordem:
        n = R.disp[s]
        if R.efeito[s] == "FU" and n not in R.carga and pad.match(elo[n]) and R.chave[n]["tipo"] != "RD":      # religador não tem elo: o que estiver escrito é erro de cadastro
            v = 34.5 if R.al[s][:2] in ("LD", "PS") else 13.8; a = corrente(elo[n]) * (1 if elo[n][-1] == "H" else 1.5) * v * (3 ** -.5 if R.mono[s] else 3 ** .5); R.carga[n] = ac[s], a
    R.elo_ruim = {n for n, (c, a) in R.carga.items() if c > a * X["elo_nao_aguenta_acima_de"]}
    R.perto_rl = set()                                              # 1º fusível da linha principal a menos de 300 m do religador
    for r in range(N):
        if R.efeito[r] != "RL": continue
        s, d = r, 0.0
        while R.filhos[s]:
            d += R.m[s]; s = max(R.filhos[s], key=lambda f: sub[f])
            if R.efeito[s] == "RL" or d >= X["metros_do_primeiro_fusivel"]: break
            if R.efeito[s] == "FU" and not R.tem_rl[s]: R.perto_rl.add(s); break


def corta(R, X, s):
    """Proteção de verdade na entrada do vão, que não é religador 79: encerra o T1. Lâmina e elo que não aguenta a carga não contam."""
    n = R.disp[s]
    return R.efeito[s] == "FU" and not (R.chave[n]["tipo"] == "FR" and R.elo[n] in VAZIO and not X["lamina_no_fusivel_religador_abre_t3"]) and not (n in R.elo_ruim and not X["elo_que_nao_aguenta_abre_t3"])


def caminho(R, s):
    """Do vão até o disjuntor; None se o pedaço não chega nele."""
    L = []
    while s is not None: L.append(s); s = R.pai[s]
    return L if L[-1] in R._raiz else None


def corredores(R, X):
    """T1 por ligação. Entre subestações: só se o caminho inteiro for trifásico e só tiver religador 79 (João, 21/12/2026).
    Entre cidades: do disjuntor até a área urbana de outra cidade, parando no 1º monofásico ou na 1ª proteção que não é religador 79."""
    from scipy.spatial import cKDTree
    import numpy as np
    R._raiz = set(R.raiz); fr = set(X["fronteira_conta_como_subestacao"]); ns = [n for n in R.adj]; T = cKDTree(np.array([R.xy[n] for n in ns])); als = [{R.al[s] for s in R.adj[n]} for n in ns]
    sig = {}
    for a, s in R.se_al.items():
        if s: sig.setdefault(a[-6:], s)
    se = lambda a: R.se_al.get(a) or sig.get(a[-6:], a[-6:]); R.t1_se, R.ligacoes = set(), []
    for (s, l), nome in R.na_ends.items():
        n = R.n2[s] if l else R.n1[s]; a = R.al[s]; c = sorted((math.dist(T.data[k], R.xy[n]), k) for k in T.query_ball_point(R.xy[n], NA_M) if ns[k] != n and als[k] - {a})
        if not c: continue
        t = next(v for v in R.adj[ns[c[0][1]]] if R.al[v] != a); b = R.al[t]
        if se(a) == se(b) or a[:2] != b[:2] and not {a, b} & fr: continue
        ca, cb = caminho(R, s), caminho(R, t)
        if b in fr or a in fr: ca, cb = [x for x in ca or () if not R.mono[x]], [x for x in cb or () if not R.mono[x]]
        meio = sorted({R.disp[x] for x in (ca or []) + (cb or []) if corta(R, X, x)}); ok = bool(ca) and bool(cb) and not any(R.mono[x] for x in ca + cb) and not meio; R.ligacoes.append((nome, a, b, se(a), se(b), ok, meio))
        if ok: R.t1_se.update(ca + cb)
    for s in range(R.N):
        if R.al[s] in fr and not R.mono[s]: R.t1_se.add(s)
    c = G.base("rede_gsa_complementares.gpkg"); URB, MUN = G.Areas(c, "urbano_rural", "Urbano"), G.Areas(c, "municipios_gsa"); R.t1_cid = set()
    pt = np.array([R.geo[s][-1] if R.up[s] == R.n1[s] else R.geo[s][0] for s in range(R.N)]); meio = np.array([g[len(g) // 2] for g in R.geo]); nome = lambda A, k: A.nomes[k] if k >= 0 else None
    mu, ur = MUN.varios(pt), URB.varios(pt); R.mun, R.urb = [nome(MUN, k) for k in MUN.varios(meio)], [k >= 0 for k in URB.varios(meio)]; por = collections.defaultdict(list); den = dentro(R, URB)
    for s in R.raiz: por[R.al[s]].append(s)
    for a, rs in por.items():
        g = R.geo[rs[0]]; p0 = g[0] if R.up[rs[0]] == R.n1[rs[0]] else g[-1]; m0, u0 = MUN.onde(*p0), URB.onde(*p0); m, ent, p = collections.Counter(), {}, list(rs)
        while p:
            s = p.pop(); p.extend(R.filhos[s])
            if nome(MUN, mu[s]) == m0: continue
            for u, x in den.get(s, {}).items():
                if u not in (u0, m0): m[u] += x
            u = nome(URB, ur[s])
            if u and u not in (u0, m0) and (u not in ent or R.dist[s] < R.dist[ent[u]]): ent[u] = s
        for u in m:
            if m[u] < X["area_urbana_minima_m"] or u not in ent: continue
            for x in reversed(caminho(R, ent[u]) or ()):
                if R.mono[x] or corta(R, X, x): break
                R.t1_cid.add(x)


def classifica(R, X):
    """Desce do disjuntor. base = classe que passa para os filhos; dono = ativo que decidiu; age = o ativo abriu trecho aqui; prot = última proteção de verdade acima do vão."""
    N = R.N; cor = R.t1_se | R.t1_cid; R.classe, R.base, R.dono, R.prot, R.age = [3] * N, [0] * N, [None] * N, [None] * N, bytearray(N); ilha = set(R.ilha)
    for s in R.ordem:
        p = R.pai[s]; d, o = (R.base[p], R.dono[p]) if p is not None else (3, "sem ligação") if s in ilha else (1, "DJ"); n = R.disp[s]
        if s in cor: d, o = 1, "DJ"
        elif R.efeito[s] == "RL": d, o, R.age[s] = 2, n, 1
        elif corta(R, X, s) and not (R.tem_rl[s] and not X["fusivel_com_religador_depois_abre_t3"] or s in R.perto_rl and not X["primeiro_fusivel_ate_300m_do_religador_abre_t3"]): d, o, R.age[s] = 3, n, 1
        R.base[s], R.dono[s], R.prot[s] = d, o, n if R.efeito[s] == "RL" or corta(R, X, s) else R.prot[p] if p is not None else "DJ"; R.classe[s] = 1 if s in cor else 3 if R.mono[s] else d
        if R.disp[s] and not R.age[s] and R.classe[s] == 3 and p is not None and R.classe[p] < 3: R.age[s] = 1      # a linha vira monofásica logo depois da proteção: o trecho começa nela, valha ou não o elo


def km(R, c=None):
    x = collections.Counter()
    for a, m in zip(c or R.classe, R.m): x[a] += m
    return [round(x[i] / 1000) for i in (1, 2, 3)]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); t = time.time(); X = json.load(open(os.path.join(G.RAIZ, "regras.json"), encoding="utf-8"))["classe"]; R = le_rede(); d = lambda x: print("  classe: %-30s %4.0f s" % (x, time.time() - t), flush=True)
    d("rede lida"); prepara(R, X); d("dispositivos"); corredores(R, X); d("ligações entre SEs e cidades"); classifica(R, X); d("T1 %d, T2 %d, T3 %d km" % tuple(km(R)))
    S = {k: getattr(R, k) for k in ("classe", "base", "dono", "age", "efeito", "disp", "mono", "mun", "urb", "carga", "elo_ruim", "ligacoes", "ordem", "raiz", "ilha", "t1_se", "t1_cid", "tem_rl")}; S["regras"] = X
    with open(os.path.join(G.local("trabalho"), "classe.pkl"), "wb") as f: pickle.dump(S, f, protocol=5)
    d("gravado")
