"""Passo 6 - Mapa: escreve a rede em arquivos únicos de mapa vetorial (PMTiles), lidos aos pedaços pelo navegador.
Cada linha leva a classe, o alimentador, o trecho e a última limpeza. As cores e os botões são da tela, não daqui."""
import collections, gzip, json, math, os, struct, time

EXT, BUF, ZMIN, ZMAX = 4096, 80, 5, 14


def vi(n):                                    # varint
    o = bytearray()
    while n > 127:
        o.append(n & 127 | 128); n >>= 7
    o.append(n); return bytes(o)


def merc(la, lo):                             # 0..1 no mundo
    return (lo + 180) / 360, (1 - math.log(math.tan(math.radians(la)) + 1 / math.cos(math.radians(la))) / math.pi) / 2


def dp(P, tol):                               # Douglas-Peucker sem recursão
    n = len(P)
    if n < 3: return P
    k = [False] * n; k[0] = k[-1] = True; st = [(0, n - 1)]
    while st:
        a, b = st.pop(); x0, y0 = P[a]; dx, dy = P[b][0] - x0, P[b][1] - y0; L = math.hypot(dx, dy); m = 0; j = 0
        for i in range(a + 1, b):
            d = abs(dx * (P[i][1] - y0) - dy * (P[i][0] - x0)) / L if L else math.hypot(P[i][0] - x0, P[i][1] - y0)
            if d > m: m, j = d, i
        if m > tol: k[j] = True; st += [(a, j), (j, b)]
    return [p for p, q in zip(P, k) if q]


def corta(a, b, x0, y0, x1, y1):              # Liang-Barsky: pedaço da reta dentro da caixa
    dx, dy = b[0] - a[0], b[1] - a[1]; t0, t1 = 0., 1.
    for p, q in ((-dx, a[0] - x0), (dx, x1 - a[0]), (-dy, a[1] - y0), (dy, y1 - a[1])):
        if p == 0:
            if q < 0: return None
        else:
            r = q / p
            if p < 0:
                if r > t1: return None
                t0 = max(t0, r)
            else:
                if r < t0: return None
                t1 = min(t1, r)
    return (a[0] + t0 * dx, a[1] + t0 * dy), (a[0] + t1 * dx, a[1] + t1 * dy), t0 > 0, t1 < 1


def linhas_por_tile(P, z):
    """P em unidades do tile (EXT por tile). Devolve {(tx, ty): [linha, ...]}, já recortado com a folga."""
    out = {}
    for a, b in zip(P, P[1:]):
        for tx in range(int((min(a[0], b[0]) - BUF) // EXT), int((max(a[0], b[0]) + BUF) // EXT) + 1):
            for ty in range(int((min(a[1], b[1]) - BUF) // EXT), int((max(a[1], b[1]) + BUF) // EXT) + 1):
                r = corta(a, b, tx * EXT - BUF, ty * EXT - BUF, (tx + 1) * EXT + BUF, (ty + 1) * EXT + BUF)
                if not r: continue
                p, q, novo, _ = r
                L = out.setdefault((tx, ty), [])
                p = (round(p[0] - tx * EXT), round(p[1] - ty * EXT)); q = (round(q[0] - tx * EXT), round(q[1] - ty * EXT))
                if L and not novo and L[-1][-1] == p:
                    if q != p: L[-1].append(q)
                elif p != q: L.append([p, q])
    return out


def geom(linhas):
    x = y = 0; o = bytearray(); zz = lambda n: vi(n << 1 ^ n >> 31 if n >= 0 else (-n << 1) - 1)
    for L in linhas:
        o += b"\x09" + zz(L[0][0] - x) + zz(L[0][1] - y) + vi(len(L) - 1 << 3 | 2); x, y = L[0]
        for p in L[1:]:
            o += zz(p[0] - x) + zz(p[1] - y); x, y = p
    return bytes(o)


def camada(nome, feats):
    """feats: [(id, {chave: valor}, geom_bytes, tipo)] -> bytes da camada MVT."""
    K, V, kb, vb, fs = {}, {}, bytearray(), bytearray(), bytearray()
    for i, at, g, tp in feats:
        tg = bytearray()
        for k, v in at.items():
            if k not in K: K[k] = len(K); e = k.encode(); kb += b"\x1a" + vi(len(e)) + e
            if (k0 := (type(v), v)) not in V:
                V[k0] = len(V)
                e = b"\x28" + vi(v) if isinstance(v, int) else b"\x0a" + vi(len(v.encode())) + v.encode()
                vb += b"\x22" + vi(len(e)) + e
            tg += vi(K[k]) + vi(V[k0])
        f = (b"\x08" + vi(i) if i is not None else b"") + b"\x12" + vi(len(tg)) + bytes(tg) + b"\x18" + bytes([tp]) + b"\x22" + vi(len(g)) + g
        fs += b"\x12" + vi(len(f)) + f
    n = nome.encode(); c = b"\x0a" + vi(len(n)) + n + bytes(fs) + bytes(kb) + bytes(vb) + b"\x28" + vi(EXT) + b"\x78\x02"
    return b"\x1a" + vi(len(c)) + c


def hilbert(z, x, y):
    a = (4 ** z - 1) // 3; d = 0; s = 1 << z >> 1
    while s:
        rx, ry = int(x & s > 0), int(y & s > 0); d += s * s * (3 * rx ^ ry)
        if ry == 0:
            if rx: x, y = s - 1 - x, s - 1 - y
            x, y = y, x
        s >>= 1
    return a + d


def pmtiles(arq, tiles, meta, caixa=(-50.8, -13.5, -45.6, -5.1), zc=(-48.3, -10.2, 6), zmin=ZMIN):
    """tiles {(z, x, y): bytes gz} -> arquivo PMTiles v3."""
    ids = sorted((hilbert(*k), k) for k in tiles); dados = bytearray(); ent = []; vis = {}
    for i, k in ids:
        b = tiles[k]; o = vis.get(b)
        if o is None: o = vis[b] = len(dados); dados += b
        ent.append((i, o, len(b)))
    def dire(E):
        o = bytearray(vi(len(E))); u = 0
        for e in E: o += vi(e[0] - u); u = e[0]
        o += b"".join(vi(e[3] if len(e) > 3 else 1) for e in E) + b"".join(vi(e[2]) for e in E)
        for j, e in enumerate(E): o += vi(0 if j and e[1] == E[j - 1][1] + E[j - 1][2] else e[1] + 1)
        return gzip.compress(bytes(o), mtime=0)
    raiz, folhas = dire(ent), b""
    n = 4096
    while len(raiz) > 16000:
        folhas = bytearray(); R = []
        for j in range(0, len(ent), n):
            f = dire(ent[j:j + n]); R.append((ent[j][0], len(folhas), len(f), 0)); folhas += f
        raiz = dire(R); n *= 2
    mt = gzip.compress(json.dumps(meta).encode(), mtime=0); o1 = 127 + len(raiz); o2 = o1 + len(mt); o3 = o2 + len(folhas)
    E7 = lambda v: int(round(v * 1e7))
    h = b"PMTiles\x03" + struct.pack("<8Q", 127, len(raiz), o1, len(mt), o2, len(folhas), o3, len(dados)) + struct.pack("<3Q", len(ent), len(ent), len(vis)) \
        + bytes([1, 2, 2, 1, zmin, ZMAX]) + struct.pack("<4i", *map(E7, caixa)) + bytes([zc[2]]) + struct.pack("<2i", E7(zc[0]), E7(zc[1]))
    assert len(h) == 127, len(h)
    with open(arq, "wb") as f: f.write(h + raiz + mt + bytes(folhas) + bytes(dados))
    return len(ent)




def fecha(arq, camadas, zmin=ZMIN):
    """camadas {nome: {(z, x, y): [feições]}} -> grava o arquivo. Devolve (MB, tiles, maior em kB)."""
    G, ks = {}, {k for v in camadas.values() for k in v}
    for k in ks: G[k] = gzip.compress(b"".join(camada(n, v[k]) for n, v in camadas.items() if k in v), 6, mtime=0)
    pmtiles(arq, G, {"vector_layers": [{"id": n, "fields": {}, "minzoom": zmin, "maxzoom": ZMAX} for n in camadas]}, zmin=zmin)
    return round(os.path.getsize(arq) / 1e6, 1), len(G), round(max(map(len, G.values())) / 1e3)


def linhas(R, chave):
    """Emenda os vãos seguidos com a mesma chave numa linha só. chave(s) -> tupla de atributos (o 1º é o trecho)."""
    out, p = [], [(s, None) for s in R.raiz + R.ilha]
    while p:
        s, L = p.pop()
        while True:
            k = chave(s); g = R.geo[s] if R.up[s] == R.n1[s] else R.geo[s][::-1]
            if L is None or L[0] != k: L = [k, list(g)]; out.append(L)
            else: L[1] += g[1:] if g[0] == L[1][-1] else g
            f = R.filhos[s]
            if not f: break
            p.extend((x, None) for x in f[1:]); s = f[0]
    return out


def poe_linhas(tiles, L, atributos, zs, mini=None):
    """L = [(id, atributos, pontos lat/lon)]. mini(atributos, z) = tamanho mínimo para aparecer naquele zoom."""
    M = [(i, a, [merc(*q) for q in P]) for i, a, P in L]
    for z in zs:
        e = (1 << z) * EXT; tol = 1.5 if z == ZMAX else 5
        for i, a, P in M:
            m = mini(a, z) if mini else 0
            if m is None: continue
            Q = [(x * e, y * e) for x, y in P]
            if m and max(q[0] for q in Q) - min(q[0] for q in Q) < m and max(q[1] for q in Q) - min(q[1] for q in Q) < m: continue
            for (tx, ty), G in linhas_por_tile(dp(Q, tol), z).items(): tiles[(z, tx, ty)].append((i, a, geom(G), 2))


def poe_pontos(tiles, L, zs):
    """L = [(id, atributos, (lat, lon), zoom mínimo)]."""
    zz = lambda n: vi(n << 1 if n >= 0 else (-n << 1) - 1)
    for i, a, q, zm in L:
        x, y = merc(*q)
        for z in zs:
            if z < zm: continue
            X, Y = x * (1 << z), y * (1 << z); tiles[(z, int(X), int(Y))].append((i, a, b"\x09" + zz(round((X % 1) * EXT)) + zz(round((Y % 1) * EXT)), 1))


def rede(R, FX, ULT, IN, ULTI, arq):
    """Média tensão com classe, última limpeza (d) e última inspeção (i), mais as OS de faixa criadas e pendentes."""
    ci = [o["dia"].year if o["dia"] else 0 for o in IN]
    cod = [o["dia"].year * 10000 + o["dia"].month * 100 + o["dia"].day if o["dia"] else 0 for o in FX]; t, ab = collections.defaultdict(list), collections.defaultdict(list)
    L = [(k[0] + 1, {"c": k[1], "a": k[2], **({"d": k[3]} if k[3] else {}), **({"i": k[4]} if k[4] else {}), **({"n": R.trechos[k[0]]["nome"]} if k[1] < 3 else {})}, P) for k, P in linhas(R, lambda s: (R.trecho[s], R.classe[s], R.al[s], cod[ULT[s]] if ULT[s] is not None else 0, ci[ULTI[s]] if ULTI[s] is not None else 0))]
    poe_linhas(t, L, None, range(ZMAX, ZMIN - 1, -1), lambda a, z: 0 if z == ZMAX or a["c"] < 3 else 10)
    dono = {}
    for i, o in enumerate(FX):
        if o["sit"] in ("criada", "pendente"):
            for s in o["vaos"]: dono.setdefault(s, i)
    A = [(k[0] + 1, {"s": 1 if FX[k[0]]["sit"] == "criada" else 2, "c": k[1], "a": k[2]}, P) for k, P in linhas(R, lambda s: (dono.get(s, -1), R.classe[s], R.al[s])) if k[0] >= 0]
    poe_linhas(ab, A, None, range(ZMAX, 6, -1)); return fecha(arq, {"mt": t, "ab": ab}), len(L), len(A)


def ativos(R, trafos, arq):
    """Subestações, disjuntores, chaves e trafos. A chave que abre trecho leva a classe que ABRE; as outras, a da linha."""
    import gis as G
    L, i = [], 0; abre = {R.disp[s]: R.classe[s] for s in reversed(R.ordem) if R.age[s]}
    for sig, nome, x, y in R.se: i += 1; L.append((i, {"k": "SE", "n": sig, "o": G.bonito(nome)}, G.utm_ll(x, y), 5))
    for a, (n, origem) in R.fonte.items():
        if origem == "disjuntor": i += 1; L.append((i, {"k": "DJ", "n": "DJ " + a, "a": a, "c": 1}, G.utm_ll(*R.xy[n]), 7))
    for n, c in R.chave.items():
        ss = R.adj.get(c["no"], ()); al = next((R.al[s] for s in ss if R.al[s] in c["al"]), R.al[ss[0]] if ss else c["al"]); k = "RL" if c["tipo"] == "RD" and n.startswith("79") else "RO" if c["tipo"] == "RD" else c["tipo"]; i += 1
        L.append((i, {"k": k, "n": n, "a": al, "c": abre.get(n) or min((R.classe[s] for s in ss), default=3), **({"x": 1} if c["aberta"] else {}), **({"e": str(c["elo"]).replace(".", ",")} if c["elo"] not in ("", "0") else {}), **({"b": 1} if n in abre else {})}, G.utm_ll(*c["xy"]), 7 if k == "RL" else 12))
    import numpy as np; from scipy.spatial import cKDTree
    ns = list(R.adj); D, K = cKDTree(np.array([R.xy[n] for n in ns])).query(np.array([t[5] for t in trafos]), distance_upper_bound=60)
    for (_, n, al, b, kva, p, dono, fase), d, j in zip(trafos, D, K):
        s = min(R.adj[ns[j]], key=lambda s: (R.al[s] != al, R.up[s] == ns[j], s)) if d <= 60 else None      # o trafo segue a classe do vão que o alimenta
        i += 1; L.append((i, {"k": "TR", "n": n, "a": R.al[s] if s is not None else al, **({"c": R.classe[s]} if s is not None else {}), "w": str(kva).rstrip("0").rstrip(".").replace(".", ","), **({"p": 1} if dono != "Energisa" else {})}, G.utm_ll(*p), 14))
    from os_rede import especiais; from ativos import no_vao; E = especiais()
    for (_, n, al, xy, k), s in zip(E, no_vao(R, [(n, al, "", xy) for _, n, al, xy, _ in E])):
        if s is not None: i += 1; L.append((i, {"k": k, "n": n, "a": R.al[s], "c": R.classe[s]}, G.utm_ll(*xy), 10))
    t = collections.defaultdict(list); poe_pontos(t, L, range(ZMAX, ZMIN - 1, -1)); return fecha(arq, {"at": t}), collections.Counter(x[1]["k"] for x in L)


def municipios(arq, tol=.0007):
    """Divisas dos municípios e contorno do estado, para desenhar por cima do satélite."""
    import gis as G
    c = G.base("rede_gsa_complementares.gpkg"); s = G.srs(c, "municipios_gsa"); F = []
    with open(os.path.join(G.RAIZ, "base", "municipios.json"), encoding="utf-8") as f: N = json.load(f)
    for nome, b in c.execute("select Name, geom from municipios_gsa"):
        n = N.get(G.sem_acento(nome))
        if not n or not n[1]: continue                             # pedacinho de município de outro estado
        an = [[(round(q[1], 4), round(q[0], 4)) for q in dp([G.ll(s, p) for p in a], tol)] for a in G.geom(b)]; an = [a for a in an if len(a) > 3]; m = max(an, key=len); A = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(m, m[1:])) / 2
        cx = sum((p[0] + q[0]) * (p[0] * q[1] - q[0] * p[1]) for p, q in zip(m, m[1:])) / 6 / A; cy = sum((p[1] + q[1]) * (p[0] * q[1] - q[0] * p[1]) for p, q in zip(m, m[1:])) / 6 / A
        F.append({"type": "Feature", "properties": {"n": n[0], "p": n[1], "r": n[2], "x": round(cx, 4), "y": round(cy, 4)}, "geometry": {"type": "MultiPolygon", "coordinates": [[a] for a in an]}})
    with open(os.path.join(G.RAIZ, "base", "tocantins.json")) as f: T = json.load(f)[0]
    json.dump({"mun": {"type": "FeatureCollection", "features": F}, "to": [[p[1], p[0]] for p in dp([tuple(q) for q in T], .0005)]}, open(arq, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":")); return len(F), os.path.getsize(arq) // 1000


def baixa(vaos, arq):
    """Baixa tensão, só de perto (zoom 14 em diante): uma feição por alimentador em cada pedaço do mapa. vaos = ((alimentador, é ramal), [(lat, lon)])."""
    e = (1 << ZMAX) * EXT; t = collections.defaultdict(lambda: collections.defaultdict(list))
    for al, P in vaos:
        for k, L in linhas_por_tile([(x * e, y * e) for x, y in (merc(*q) for q in P)], ZMAX).items(): t[(ZMAX, *k)][al].extend(L)
    return fecha(arq, {"bt": {k: [(None, {"a": a, **({"r": 1} if ramal else {})}, geom(L), 2) for (a, ramal), L in v.items()] for k, v in t.items()}}, zmin=ZMAX)
