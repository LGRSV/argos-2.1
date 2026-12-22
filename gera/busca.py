"""Passo 7e - Busca do olho (busca/): do número para o lugar. Ativos na raiz; po/ postes, uc/ unidades consumidoras, os/ e ss/.
Cada pasta tem um arquivo por começo de número e o _.json, que diz quais existem. A UC leva ao trafo dela, nunca à casa do cliente."""
import collections, json, os, pickle, re, shutil, sqlite3
import gis as G, os_rede as O
from servicos import servico

SITU = {"EXECUTADA": "E", "CRIADA": "C", "A REPROGRAMAR": "A", "REPROGRAMADA": "R", "DESPACHADA": "D", "PROGRAMADA": "P", "SS ATENDIDA": "E", "SS REPASSADA": "D", "SS PENDENTE": "C"}
RE_NUM = re.compile(r"(.+) (\d{1,6})/(\d{4})$")


def le_gis():
    """Postes, o trafo de cada poste da baixa tensão, o de cada UC e o de cada vão da baixa tensão (secundária e ramal). Leitura cara: uma vez por base."""
    p, b = os.path.join(G.local("trabalho"), "busca2.pkl"), os.path.join(G.local("gis"), "rede_gsa_blocos.gpkg")
    if os.path.exists(p) and os.path.getmtime(p) > os.path.getmtime(b):
        with open(p, "rb") as f: return pickle.load(f)
    c = G.base("rede_gsa_blocos.gpkg"); s = G.srs(c, "postes"); P, bt, U, V = {}, {}, {}, ({}, {}); e5 = lambda s, b: tuple(round(v * 1e5) for v in G.ll(s, G.geom(b)[0][0]))
    for i, g in c.execute("select Id, geom from postes where Estado <> 'Abandoned'"):
        if g: P[i] = e5(s, g)
    for k, q, t, a in c.execute('select fid, Id_Poste, "Trafo Alimentador", Alimentador from vaos_bt_secundario'):
        if t: V[0][k] = t
        for i in (q or "").split(";"):
            if i: bt.setdefault(i, (t or "", a or ""))
    ram = {}
    for k, i, t in c.execute('select fid, Id, "Trafo Alimentador" from vaos_bt_servico'):
        ram[i] = t
        if t: V[1][k] = t
    s = G.srs(c, "pontos_entrega")
    for u, r, g in c.execute('select "Num CDC", Id_Ramal, geom from pontos_entrega'):
        u = str(u or "").strip().lstrip("0")
        if u.isdigit() and not isinstance(U.get(u), str): U[u] = ram.get((r or "").split(";")[0]) or (e5(s, g) if g else None)
    with open(p + ".novo", "wb") as f: pickle.dump((P, bt, U, V), f, protocol=5)
    os.replace(p + ".novo", p); return P, bt, U, V


def reparte(L, cabe):
    """[(número, item)] -> {começo do número: itens}, com o começo mais comprido onde tem muito item."""
    o, fila = {}, [("", L)]
    while fila:
        k, L = fila.pop()
        if k and (len(L) <= cabe or all(c == k for c, _ in L)): o[k] = [x for _, x in L]; continue
        q = collections.defaultdict(list)
        for x in L: q[x[0][:len(k) + 1]].append(x)
        fila += q.items()
    return o


def grava(pasta, L, cabe, corpo):
    os.makedirs(pasta, exist_ok=True); K = reparte(L, cabe)
    for k, x in K.items():
        with open(f"{pasta}/{k}.json", "w", encoding="utf-8") as f: json.dump(corpo(x), f, ensure_ascii=False, separators=(",", ":"))
    with open(pasta + "/_.json", "w") as f: json.dump(sorted(K), f, separators=(",", ":"))
    return len(L)


class Lista:
    """Cada valor uma vez só; no resto do arquivo vai a posição dele."""
    def __init__(self): self.v, self.i = [], {}
    def __call__(self, x):
        if x not in self.i: self.i[x] = len(self.v); self.v.append(x)
        return self.i[x]


def tudo(R, A, TF, d, pasta):
    """d = OS_STATUS sem repetida nem cancelada; A = quem acha o ativo na rede."""
    from scipy.spatial import cKDTree
    import numpy as np
    P, bt, U, _ = le_gis(); raiz = pasta + "/busca"; of, als = G.oficial(R), set(R.al); onde, LG = {}, {}; vao = lambda s: (R.al[s], R.trechos[R.trecho[s]]["nome"], R.trecho[s] + 1); d8 = lambda x: x.year * 10000 + x.month * 100 + x.day if x == x and x else 0
    for q in ("po", "uc", "os", "ss"): shutil.rmtree(f"{raiz}/{q}", ignore_errors=True)
    for n, ps in R.postes_no.items():                             # poste da média tensão: o vão de classe mais alta que encosta nele
        s = min(R.adj.get(n, ()), key=lambda s: (R.classe[s], s), default=None)
        for i in ps:
            if s is not None and (i not in onde or R.classe[s] < R.classe[onde[i]]): onde[i] = s
    def do_poste(i):
        if i in onde: return (*vao(onde[i]), "")
        t, a = bt.get(i, ("", "")); return a if a in als else "", "", 0, t
    def po(L):
        r, p, a = Lista(), [], (0, 0, 0)                           # cada número é a diferença para o poste anterior: metade do tamanho
        for i in sorted(L, key=int): b = (int(i), *P[i]); p += [b[0] - a[0], b[1] - a[1], b[2] - a[2], r(do_poste(i))]; a = b
        return dict(r=r.v, p=p)
    N = {"postes": grava(raiz + "/po", [(i, i) for i in P], 4000, po)}
    ids = list(P); T = cKDTree(np.array([P[i] for i in ids], float)); perto = lambda q, m=300: (lambda x: ids[x[1]] if x[0] < m else None)(T.query(q))      # m em 1e-5 grau, cerca de 1 metro
    tr = {t[1]: t for t in TF if t[1]}
    def uc(L):
        o, a = [], 0
        for u in sorted(L, key=int):
            t = U[u]; i = perto(t) if isinstance(t, tuple) else None; x = t if isinstance(t, str) and t in tr else [int(i), *P[i], *do_poste(i)] if i else None
            if x: o += [int(u) - a, x]; a = int(u)
        return dict(u=o)
    N["UCs"] = grava(raiz + "/uc", [(u, u) for u, t in U.items() if t], 5000, uc)
    c = G.base("rede_gsa_complementares.gpkg"); s = G.srs(c, "subestacoes"); SE = {}                                                            # a OS de subestação traz o Id dela (190-88) ou a sigla (2CLN)
    for i, k, n, g in c.execute('select Id, "Sigla da Subestação", Nome, geom from subestacoes'):
        if g: SE["190-" + str(i)] = SE[k or i] = ("SE " + G.bonito(n), "", "", 0, *(round(v * 1e5) for v in G.ll(s, G.geom(g)[0][0])))
    def lugar(al, el, es):
        q = (al, el, es)
        if q not in LG:
            v = A.acha(al, "", el, es, True)[0]; i = es[4:] if es.startswith("190-") else ""; at = of(el) if el and el != al else "poste " + i if i in P else ""
            if v: n = O.no_do(R, A, q, v); s = O.vao_do(R, A, al, n, el); s = v[0] if s is None else s; la, lo = G.utm_ll(*R.xy[n]); LG[q] = (at, *vao(s), *(P.get(i) or (round(la * 1e5), round(lo * 1e5))))
            elif i in P: a, t, k, _ = do_poste(i); LG[q] = (at, a or al, t, k, *P[i])
            else: LG[q] = SE.get(es) or SE.get(al) or (at, al, "", 0, 0, 0)
        return LG[q]
    def ordens(L):
        e, s, v, o = Lista(), Lista(), Lista(), []
        for num, tipo, sit, dia, lim, (at, al, t, k, la, lo), mais in sorted(L): m = RE_NUM.match(num); o += [e(m[1] + "|" + m[3]), int(m[2]), s(tipo), sit, dia, lim, at, v((al, t, k)), la, lo, *mais]
        return dict(e=e.v, s=s.v, v=v.v, o=o)
    L = []; tp = {}; ab = collections.defaultdict(lambda: dict(pt=[], tp=Lista(), os=[], ss=[])); ip = {}
    def ponto(q):                                                 # lugar do serviço, uma vez por ativo, no arquivo do alimentador
        at, al, _, k, la, lo = q; g = ab[al]["pt"]
        if (q := (al, at, k, la, lo)) not in ip: ip[q] = len(g); g.append([at, la / 1e5, lo / 1e5, R.trechos[k - 1]["classe"] if k else 0, k])
        return ip[q]
    for r in d.itertuples():
        m = RE_NUM.match(r.num); ex = r.SITUACAO == "EXECUTADA"
        if not m: continue
        t = r.DESCESQUEMA or ""; t = tp.setdefault(t, servico(t)) if t not in tp else tp[t]; dia = d8(r.FIM_EXEC) or d8(r.INICIO_EXEC) if ex else d8(r.DATA_CRIACAO)
        q = lugar(r.ALIMENTADOR or "", r.ELEMENTO or "", r.ESTRUTURA or ""); L.append((m[3] + m[2].zfill(6), (r.num, t, SITU.get(r.SITUACAO, "C"), dia, 0 if ex else d8(r.DATA_LIMITE), q, ())))
        if not ex and q[1] in als: ab[q[1]]["os"].append([r.num, ab[q[1]]["tp"](t), SITU.get(r.SITUACAO, "C"), dia, d8(r.DATA_LIMITE), ponto(q)])
    N["OS"] = grava(raiz + "/os", L, 2500, ordens); N["OS com ponto"] = sum(1 for _, x in L if x[5][4]); L = []
    try: arq = G.local("ss")
    except KeyError: arq = ""
    if arq and os.path.exists(arq):
        c = sqlite3.connect("file:%s?mode=ro" % arq.replace("\\", "/"), uri=True); dn = lambda x: int(x[:10].replace("-", "")) if x and re.match(r"\d{4}-\d\d-\d\d", x) else 0
        for num, sit, tipo, ab_, te, li, o, al, cod, gid, la, lo in c.execute("select num, situacao, tipo, abertura, termino, limite, os, al, cod, gid, lat, lon from ss where situacao <> 'SS CANCELADA'"):
            num = re.sub(r"\s+", " ", num).strip(); m = RE_NUM.match(num)
            if not m: continue
            q = lugar(al or "", cod or "", "190-%s" % gid if gid else ""); i = perto((la * 1e5, lo * 1e5)) if not q[4] and la else None
            if i: a, t, k, _ = do_poste(i); q = (q[0] or "poste " + i, a or q[1], t, k, *P[i])
            L.append((m[3] + m[2].zfill(6), (num, servico(tipo), SITU.get(sit, "C"), dn(te) if sit == "SS ATENDIDA" else dn(ab_), dn(li) if sit != "SS ATENDIDA" else 0, q, (re.sub(r"\s+", " ", o or "").strip(),))))
            if q[1] in als: ab[q[1]]["ss"].append([num, ab[q[1]]["tp"](servico(tipo)), SITU.get(sit, "C"), dn(ab_), dn(te) if sit == "SS ATENDIDA" else 0, dn(li), re.sub(r"\s+", " ", o or "").strip(), ponto(q)])
        N["SS"] = grava(raiz + "/ss", L, 2500, ordens); N["SS com ponto"] = sum(1 for _, x in L if x[5][4])
    os.makedirs(pasta + "/ab", exist_ok=True)                     # o que ainda não foi feito e as solicitações de serviço de cada alimentador: histórico do ativo e tabela
    for al in als:
        x = ab[al]; x["tp"] = x["tp"].v; x["os"].sort(key=lambda r: -r[3]); x["ss"].sort(key=lambda r: -r[3])
        with open(f"{pasta}/ab/{al}.json", "w", encoding="utf-8") as f: json.dump(x, f, ensure_ascii=False, separators=(",", ":"))
    N["OS abertas"], N["SS por alimentador"] = sum(len(x["os"]) for x in ab.values()), sum(len(x["ss"]) for x in ab.values()); N["ate ss"] = max((r[3] for x in ab.values() for r in x["ss"]), default=0)
    N["MB"] = round(sum(os.path.getsize(os.path.join(p, f)) for p, _, fs in os.walk(raiz) for f in fs) / 1e6, 1); N["arquivos"] = sum(len(fs) for _, _, fs in os.walk(raiz)); return N
