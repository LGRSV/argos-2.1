"""Passo 1 - Rede: a média tensão do GIS ligada de verdade, do disjuntor até a ponta.
Como o GIS liga os vãos (conferido em auditoria): a ligação é o vértice idêntico; o jumper une pontas no mesmo poste; o poste
não liga nada sozinho; a chave aberta (NA) solta só a ponta do vão que o conector dela aponta.
Saída: trabalho/rede.pkl (dict). Não calcula classe: isso é do passo 2."""
import collections, heapq, json, math, os, pickle, re, sys, time
import numpy as np
from scipy.spatial import cKDTree
import gis as G

RESERVA_M, PONTE_M, TOCO_FRAC, TOCO_M, ATIVO_M = 3.0, 5.0, .10, 25.0, 30.0
ku = lambda p: (round(p[0] * 1000), round(p[1] * 1000))          # vértice com precisão de 1 mm


class Rede: pass


def _acha(par, x):
    r = x
    while par[r] != r: r = par[r]
    while par[x] != r: par[x], x = r, par[x]
    return r


def le_vaos(R, con):
    P = {i: G.geom(b)[0][0] for i, b in con.execute("select Id, geom from postes") if b}
    R.vid, R.al, R.fase, R.blo, R.m, R.pts, R.pp, R.uso = [], [], [], [], [], [], [], []; R.fora = collections.Counter()
    for i, est, al, fase, ps, blo, comp, uso, b in con.execute("select Id, Estado, Alimentador, FaseConcat, Id_Poste, Name_Bloco, compr_geom_m, Uso, geom from vaos_mt"):
        if est == "Removed" or not al: R.fora["removido" if est == "Removed" else "sem alimentador"] += 1; continue
        pts = [p for l in G.geom(b) for p in l]
        if len(pts) < 2: R.fora["sem desenho"] += 1; continue
        ps = (ps or "").split(";"); p1, p2 = (q if q in P else None for q in (ps if len(ps) == 2 else ("", "")))
        if len(ps) == 1 and ps[0] in P:                            # um poste só: vale a ponta mais perto dele
            if math.dist(pts[0], P[ps[0]]) <= math.dist(pts[-1], P[ps[0]]): p1 = ps[0]
            else: p2 = ps[0]
        if p1 and p2 and math.dist(pts[0], P[p1]) + math.dist(pts[-1], P[p2]) > math.dist(pts[0], P[p2]) + math.dist(pts[-1], P[p1]): p1, p2 = p2, p1
        R.vid.append(i); R.al.append(al); R.fase.append(fase or ""); R.blo.append(blo or ""); R.pts.append(pts); R.pp.append((p1, p2)); R.uso.append(uso or "")
        R.m.append(comp if isinstance(comp, (int, float)) and comp > 0 else sum(math.dist(a, b) for a, b in zip(pts, pts[1:])))
    R.N = len(R.vid)


def liga(R, con, e):
    """Nós: vértice exato + jumpers; a NA solta a ponta dela; encaixe de reserva até 3 m só entre pedaços separados."""
    N = R.N; nid, EA, EZ = {}, [0] * N, [0] * N
    for s in range(N):
        EA[s] = nid.setdefault(ku(R.pts[s][0]), len(nid)); EZ[s] = nid.setdefault(ku(R.pts[s][-1]), len(nid))
    R.nid, R.EA, R.EZ, NN = nid, EA, EZ, len(nid); R.NN = NN; par = R.par = list(range(NN + 2 * N)); find = lambda x: _acha(par, x)
    vxy = [None] * NN
    for k, n in nid.items(): vxy[n] = (k[0] / 1000.0, k[1] / 1000.0)
    for est, b in con.execute("select Estado, geom from jumpers_mt"):
        p = [q for l in G.geom(b) for q in l] if est != "Removed" else ()
        if len(p) > 1 and ku(p[0]) in nid and ku(p[-1]) in nid:
            a, z = find(nid[ku(p[0])]), find(nid[ku(p[-1])])
            if a != z: par[a] = z
    pontas = collections.defaultdict(list)
    for s in range(N): pontas[EA[s]].append((s, 0)); pontas[EZ[s]].append((s, 1))
    R.chaves, R.na_ends, na_vert = [], {}, set()
    for i, nome, normal, sub, al, elo, rota, b in e.execute('select Id, Name, "Estado Normal", "Style Subcode", Alimentador, "Cap. do dispositivo de Proteção E S", UTM_ROTA, geom '
                                                           'from equipamentos_isolacao where "Tipo de Rede"=\'MV\''):
        g = G.geom(b); v = [float(x) for x in re.findall(r"-?\d+\.?\d*", rota or "")]; a, z = ((v[0], v[1]), (v[-2], v[-1])) if len(v) >= 4 else (None, None)
        pt = g[0][0] if g else a
        if not pt: continue
        aberta = normal == "Open" or ",NA" in (sub or "").replace(" ", ""); R.chaves.append((i, nome or "", (sub or "??")[:2], aberta, al or "", str(elo or "").strip(), pt))
        pin = next((nid[ku(p)] for p in (g[0][0] if g else None, a, z) if p and ku(p) in nid), None)
        if pin is None or not aberta: continue
        na_vert.add(pin)
        if not a: continue
        dx, dy = z[0] - a[0], z[1] - a[1]; L = math.hypot(dx, dy); melhor = (-2.0, None)
        for s, lado in pontas[pin]:                                # o vão que o conector da chave aponta
            p = R.pts[s] if lado == 0 else R.pts[s][::-1]; q = next((w for w in p[1:] if math.dist(w, p[0]) > .3), p[-1]); ex, ey = q[0] - p[0][0], q[1] - p[0][1]; le = math.hypot(ex, ey)
            c = (dx * ex + dy * ey) / (L * le) if L and le else -2.0
            if c > melhor[0]: melhor = c, (s, lado)
        if melhor[1]: R.na_ends[melhor[1]] = nome or ""
    no = lambda s, l: NN + 2 * s + l if (s, l) in R.na_ends else find(EZ[s] if l else EA[s])
    R.encaixes = _reserva(R, no, vxy, na_vert, find)
    R.n1, R.n2 = [no(s, 0) for s in range(N)], [no(s, 1) for s in range(N)]; R.xy = {}
    for s in range(N): R.xy.setdefault(R.n1[s], R.pts[s][0]); R.xy.setdefault(R.n2[s], R.pts[s][-1])
    R.adj = collections.defaultdict(list); R.postes_no = collections.defaultdict(set)
    for s in range(N):
        if R.n1[s] != R.n2[s]: R.adj[R.n1[s]].append(s); R.adj[R.n2[s]].append(s)
        for p, n in zip(R.pp[s], (R.n1[s], R.n2[s])):
            if p: R.postes_no[n].add(p)


def _reserva(R, no, vxy, na_vert, find):
    N, par = R.N, R.par; cp = {}; grau = collections.Counter(); postes = collections.defaultdict(set); grade = collections.defaultdict(list)
    def cf(x): cp.setdefault(x, x); return _acha(cp, x)
    for s in range(N):
        a, b = no(s, 0), no(s, 1); grau[a] += 1; grau[b] += 1; ra, rb = cf(a), cf(b)
        if ra != rb: cp[ra] = rb
        for l, n in ((0, a), (1, b)):
            if R.pp[s][l]: postes[n].add(R.pp[s][l])
            if (s, l) not in R.na_ends:
                v = R.EZ[s] if l else R.EA[s]; x, y = vxy[v]; grade[(R.al[s], int(x // RESERVA_M), int(y // RESERVA_M))].append((v, s, l))
    na_nos = {find(v) for v in na_vert}; props = []
    for s in range(N):
        for l in (0, 1):
            n, v = no(s, l), R.EZ[s] if l else R.EA[s]
            if (s, l) in R.na_ends or grau[n] != 1 or v in na_vert or n in na_nos: continue
            x, y = vxy[v]; outro, melhor, cx, cy = no(s, 1 - l), None, int(x // RESERVA_M), int(y // RESERVA_M)
            for i in (-1, 0, 1):
                for j in (-1, 0, 1):
                    for w, t, lt in grade.get((R.al[s], cx + i, cy + j), ()):
                        d = math.dist((x, y), vxy[w])
                        if w == v or d > RESERVA_M or melhor and d >= melhor[0]: continue
                        q = find(w); ps = postes.get(q)
                        if q == n or q == outro or q in na_nos or w in na_vert or cf(q) == cf(n) or R.pp[s][l] and ps and R.pp[s][l] not in ps: continue
                        melhor = d, w, q, t, lt
            if melhor: props.append((melhor[0], s, l, v, n) + melhor[1:])
    feitos = []
    for d, s, l, v, n0, w, m0, t, lt in sorted(props):
        rn, rm = cf(n0), cf(m0)
        if rn == rm or find(v) == find(w) or find(w) == no(s, 1 - l): continue
        par[find(v)] = find(w); cp[rn] = rm; feitos.append((R.al[s], R.vid[s], R.vid[t], round(d, 3), *(round(c, 6) for c in G.utm_ll(*vxy[v]))))
    return feitos


def poe_ativos(R):
    """Nó de cada ativo: o vértice onde ele está; se não houver, o nó mais perto do alimentador dele, até 30 m."""
    ns = np.array(list(R.adj)); XY = np.array([R.xy[n] for n in ns]); todos = cKDTree(XY); als = [{R.al[s] for s in R.adj[n]} for n in ns]; por = collections.defaultdict(list)
    for k, a in enumerate(als):
        for x in a: por[x].append(k)
    arv = {}
    def no(p, al):
        v = R.nid.get(ku(p)); n = _acha(R.par, v) if v is not None else None
        if n is not None and n in R.adj and (not al or any(R.al[s] == al for s in R.adj[n])): return n
        if al in por:
            if al not in arv: arv[al] = cKDTree(XY[por[al]])
            d, k = arv[al].query(p, distance_upper_bound=ATIVO_M)
            if d <= ATIVO_M: return int(ns[por[al][k]])
        d, k = todos.query(p, distance_upper_bound=ATIVO_M); return int(ns[k]) if d <= ATIVO_M else None
    R.no_de = no; R.chave = {}
    for i, nome, tipo, aberta, al, elo, p in R.chaves:
        n = no(p, al)
        if n is not None: R.chave[nome] = dict(no=n, aberta=aberta, al=al, xy=p, tipo=tipo, elo=elo, id=i)


def fontes(R, comp, pedacos):
    """De onde sai cada alimentador: o disjuntor (base/fontes.json); sem ele, a ponta mais perto da subestação."""
    with open(os.path.join(G.RAIZ, "base", "fontes.json"), encoding="utf-8") as f: F = json.load(f)
    c = G.base("rede_gsa_complementares.gpkg"); s0 = G.srs(c, "subestacoes"); R.se = []
    for nome, sig, b in c.execute('select Nome, "Sigla da Subestação", geom from subestacoes'):
        p = [q for l in G.geom(b) for q in l]
        if p: q = (sum(x for x, _ in p) / len(p), sum(y for _, y in p) / len(p)); R.se.append(((sig or nome or "").strip(), nome or "", *(q if s0 == 31982 else G.ll_utm(q[1], q[0]))))
    SX = np.array([s[2:] for s in R.se]); R.fonte, R.se_al = {}, {}
    for al, ss in R.por_al.items():
        f = F.get(al) or {}; R.se_al[al] = f.get("se"); pp = [(R.n1[s], R.pts[s][0]) for s in ss] + [(R.n2[s], R.pts[s][-1]) for s in ss]; X = np.array([p for _, p in pp])
        if f.get("dj"):
            q = G.ll_utm(*f["dj"]); k = int(((X - q) ** 2).sum(1).argmin()); s = ss[k % len(ss)]; n, ped = pp[k][0], comp[s]
            if ped and pedacos[al][ped][0] < TOCO_FRAC * sum(k for k, _ in pedacos[al]):        # disjuntor num toco dentro da subestação
                t = np.array([R.pts[z][i] for z in pedacos[al][ped][1] for i in (0, -1)]); pri = pedacos[al][0][1]; q = [(R.n1[z], R.pts[z][0]) for z in pri] + [(R.n2[z], R.pts[z][-1]) for z in pri]
                d, j = cKDTree(np.array([p for _, p in q])).query(t); i = int(d.argmin())
                if d[i] <= TOCO_M: n = q[int(j[i])][0]
            R.fonte[al] = n, "disjuntor"
        else:
            meu = set(ss); nos = sorted({n for n, _ in pp}); pt = [n for n in nos if sum(s in meu for s in R.adj.get(n, ())) == 1] or nos; X = np.array([R.xy[n] for n in pt])
            js = [j for j, s in enumerate(R.se) if s[0] == f.get("se")] or list(range(len(R.se))); d = ((X[:, None] - SX[None, js]) ** 2).sum(2); i, j = np.unravel_index(int(d.argmin()), d.shape)
            R.fonte[al] = pt[i], "perto da subestação " + R.se[js[j]][0]


def orienta(R):
    """Sentido da carga: menor caminho a partir da fonte. up = nó de cima, pai = vão de cima, dist = metros desde a fonte."""
    N = R.N; R.por_al = collections.defaultdict(list)
    for s in range(N): R.por_al[R.al[s]].append(s)
    comp, pedacos = [0] * N, {}
    for al, ss in R.por_al.items():
        meu, vis, L = set(ss), set(), []
        for s0 in ss:
            if s0 in vis: continue
            vis.add(s0); p, c = [s0], []
            while p:
                s = p.pop(); c.append(s)
                for n in (R.n1[s], R.n2[s]):
                    for t in R.adj.get(n, ()):
                        if t in meu and t not in vis: vis.add(t); p.append(t)
            L.append((sum(R.m[s] for s in c), c))
        L.sort(key=lambda x: -x[0]); pedacos[al] = L
        for k, (_, c) in enumerate(L):
            for s in c: comp[s] = k
    fontes(R, comp, pedacos); na_par = collections.defaultdict(list)
    for (s, l), nome in R.na_ends.items():
        p, o = R.NN + 2 * s + l, _acha(R.par, R.EZ[s] if l else R.EA[s]); na_par[p].append((o, nome)); na_par[o].append((p, nome))
    R.up, R.pai, R.dist, R.ponte, R.sem_lig = [None] * N, [None] * N, [0.0] * N, collections.defaultdict(list), []
    for al, ss in R.por_al.items():
        meu, pred, ok = set(ss), {}, set()
        def anda(raiz, d0, p0):
            h, c = [(d0, 0, raiz, p0)], 1
            while h:
                d, _, n, ps = heapq.heappop(h)
                if n in ok: continue
                ok.add(n)
                if ps is not None: pred[n] = ps
                for s in R.adj.get(n, ()):
                    if s not in meu or R.up[s] is not None: continue
                    o = R.n2[s] if R.n1[s] == n else R.n1[s]
                    if o in ok: continue
                    R.up[s], R.pai[s], R.dist[s] = n, ps, d + R.m[s]; heapq.heappush(h, (d + R.m[s], c, o, s)); c += 1
        anda(R.fonte[al][0], 0.0, None); resto = [s for s in ss if R.up[s] is None and R.n1[s] != R.n2[s]]; sobra, vis, cs = set(resto), set(), []
        for s0 in resto:
            if s0 in vis: continue
            vis.add(s0); p, c, nc = [s0], [], set()
            while p:
                s = p.pop(); c.append(s)
                for n in (R.n1[s], R.n2[s]):
                    nc.add(n)
                    for t in R.adj.get(n, ()):
                        if t in sobra and t not in vis: vis.add(t); p.append(t)
            cs.append((c, nc))
        while cs := [c for c in cs if any(R.up[s] is None for s in c[0])]:
            esc = None; ja = sorted(ok); T = cKDTree(np.array([R.xy[n] for n in ja])) if ja else None
            for k, (c, nc) in enumerate(cs):                        # 1) falta um jumper no cadastro: até 5 m e no mesmo poste
                for n in sorted(nc):
                    if not R.postes_no.get(n) or n in na_par: continue
                    for i in T.query_ball_point(R.xy[n], PONTE_M) if T else ():
                        v = ja[i]; d = math.dist(R.xy[n], R.xy[v])
                        if v not in na_par and R.postes_no.get(v, set()) & R.postes_no[n] and (esc is None or d < esc[1]): esc = "ponte", d, k, n, v, None
            if not esc: esc = next((("na", 0.0, k, n, o, nome) for k, (c, nc) in enumerate(cs) for n in sorted(nc) for o, nome in na_par.get(n, ()) if o in ok), None)       # 2) atrás de NA
            if not esc:                                            # 3) sem ligação no GIS: só para ordenar, fica marcado
                for k, (c, nc) in enumerate(cs):
                    q = sorted(nc)[:2000]; d, j = T.query(np.array([R.xy[n] for n in q])); i = int(d.argmin())
                    if esc is None or d[i] < esc[1]: esc = "sem", float(d[i]), k, q[i], ja[int(j[i])], None
            tipo, d, k, raiz, v, nome = esc; c, _ = cs.pop(k); pai = pred.get(v); d0 = (R.dist[pai] if pai is not None else 0.0) + d
            if tipo == "ponte": R.ponte[(al, v)].append(raiz); anda(raiz, d0, pai)
            else: R.sem_lig.append((al, round(sum(R.m[s] for s in c) / 1000, 3), "atrás da NA " + nome if tipo == "na" else "sem ligação no GIS")); anda(raiz, d0, None)
            for s in c:
                if R.up[s] is None: R.up[s], R.pai[s], R.dist[s] = R.n1[s], pai if tipo == "ponte" else None, d0 + R.m[s]
        for s in ss:                                               # vão com as duas pontas no mesmo nó
            if R.up[s] is None: p = pred.get(R.n1[s]); R.up[s], R.pai[s], R.dist[s] = R.n1[s], p, R.dist[p] if p is not None else 0.0


def cabecas(R):
    """Nó onde cada bloco começa (a chave que dá nome a ele)."""
    b = collections.defaultdict(list); R.cabeca = {}
    for s, n in enumerate(R.blo): b[n].append(s)
    for nome, ss in b.items():
        c = R.chave.get(nome)
        if not c: continue
        nos = {R.n1[s] for s in ss} | {R.n2[s] for s in ss}
        if c["no"] in nos: R.cabeca[nome] = c["no"]; continue
        n = min(nos, key=lambda n: math.dist(R.xy[n], c["xy"]))
        if math.dist(R.xy[n], c["xy"]) <= 60: R.cabeca[nome] = n


def monta(log=print):
    t = time.time(); R = Rede(); con, e = G.base("rede_gsa_blocos.gpkg"), G.base("rede_gsa_eto.gpkg"); d = lambda x: log("  rede: %-22s %4.0f s" % (x, time.time() - t), flush=True)
    le_vaos(R, con); d("%d vãos lidos" % R.N); liga(R, con, e); d("%d nós" % len(R.xy)); poe_ativos(R); d("%d chaves no nó" % len(R.chave)); orienta(R); d("%d alimentadores" % len(R.fonte)); cabecas(R)
    s = G.srs(con, "vaos_mt"); assert s == 31982, "o GIS mudou de sistema de coordenadas"
    R.geo = [[tuple(round(v, 6) for v in G.utm_ll(*p)) for p in L] for L in R.pts]; d("coordenadas")
    for k in ("nid", "par", "EA", "EZ", "no_de", "pts"): delattr(R, k)
    return R


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); R = monta(); p = os.path.join(G.local("trabalho"), "rede.pkl")
    with open(p + ".novo", "wb") as f: pickle.dump(R.__dict__, f, protocol=5)
    os.replace(p + ".novo", p); print("  rede pronta: %.0f MB" % (os.path.getsize(p) / 1e6))
