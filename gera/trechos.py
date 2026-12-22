"""Passo 3 - Trechos: junta os vãos da mesma classe e da mesma proteção, com nome, ativo de início e ativos de fim.
Cada religador 79 abre um T2, cada proteção abre um T3 e o T1 é um só por alimentador. O nome pode mudar; o código do vão não."""
import collections


def letra(n):
    s = ""
    while True:
        s = chr(65 + n % 26) + s; n = n // 26 - 1
        if n < 0: return s


def monta(R):
    """R.trecho[s] = índice do trecho; R.trechos = [dict(al, nome, classe, ini, ini_tipo, fim, m, fases, vaos)]."""
    N = R.N; R.trecho = [None] * N; por, T = {}, []
    for s in R.ordem:
        p, c, a = R.pai[s], R.classe[s], R.al[s]; pega = lambda k: por.get((a, c, k))
        if c == 1: k = "T1"
        elif R.age[s]: k = R.disp[s]
        elif p is not None and R.classe[p] == c: R.trecho[s] = R.trecho[p]; T[R.trecho[p]]["vaos"].append(s); continue
        elif c == R.base[s]: k = R.dono[s]                      # volta à classe depois de um vão monofásico no meio da linha
        else: k = ("mono", s)                                   # virou T3 só por ser monofásico: não tem proteção na entrada
        t = pega(k)
        if t is None:
            d = isinstance(k, tuple); poste = (R.pp[s][0] if R.up[s] == R.n1[s] else R.pp[s][1]) or ""
            t = por[(a, c, k)] = len(T); T.append(dict(al=a, classe=c, ini="DJ " + a if c == 1 else ("poste " + poste if poste else "derivação") if d else k, tipo="DJ" if c == 1 else "poste" if d else R.chave[k]["tipo"] if k in R.chave else "",
                                                       cima=R.prot[s] if d else None, dist=R.dist[s] - R.m[s], vaos=[], pai=R.trecho[p] if p is not None else None))
        R.trecho[s] = t; T[t]["vaos"].append(s)
    ord_ = collections.defaultdict(list)
    for t, x in enumerate(T): ord_[(x["al"], x["classe"])].append(t)
    for (a, c), L in ord_.items():
        for i, t in enumerate(sorted(L, key=lambda t: T[t]["dist"])): T[t]["nome"] = "T1" if c == 1 else "T%d-%s" % (c, letra(i))
    filhos = collections.defaultdict(list)
    for t, x in enumerate(T):
        if x["pai"] is not None and x["pai"] != t: filhos[x["pai"]].append(t)
    for t, x in enumerate(T):
        v = x["vaos"]; x["m"] = sum(R.m[s] for s in v); f = collections.Counter()
        for s in v: f[len(set(R.fase[s].upper()) & set("ABC"))] += R.m[s]
        x["fases"] = {k: round(m) for k, m in f.items()}; fim = [T[u]["ini"] for u in filhos[t] if T[u]["tipo"] not in ("poste", "")]
        if not fim:
            s = max(v, key=lambda s: R.dist[s]); q = (R.pp[s][1] if R.up[s] == R.n1[s] else R.pp[s][0]) or ""; fim = ["fim de linha" + (" · poste " + q if q else "")]
        x["fim"] = fim; mu = collections.Counter()
        for s in v: mu[R.mun[s]] += R.m[s]
        x["mun"] = [m for m, _ in mu.most_common() if m]
    R.trechos = T; return T


def confere(R):
    """O que tem de ser sempre verdade. Devolve a lista de problemas (vazia = pode seguir)."""
    e, T = [], R.trechos; tot = sum(R.m)
    if any(c not in (1, 2, 3) for c in R.classe): e.append("vão sem classe")
    if abs(sum(x["m"] for x in T) - tot) > 1: e.append("a soma dos trechos não dá o total da rede")
    if (n := sum(1 for s in range(R.N) if R.mono[s] and R.classe[s] < 3)): e.append("%d vãos monofásicos em T1 ou T2" % n)
    if (n := sum(1 for x in T if x["classe"] == 2 and not x["ini"].startswith("79"))): e.append("%d trechos T2 que não começam em religador 79" % n)
    if (n := sum(1 for s in range(R.N) if R.trecho[s] is None)): e.append("%d vãos sem trecho" % n)
    if len({(x["al"], x["nome"]) for x in T}) != len(T): e.append("nome de trecho repetido no alimentador")
    # o começo e o sentido de cada alimentador (revisão de 22/12/2026: três começavam no trafo de um cliente e nada barrava)
    por, livre = collections.defaultdict(list), {R.al[s] for s in R.raiz if not R.blo[s]}; f = lambda s: len(set(R.fase[s].upper()) & set("ABC"))
    for s in range(R.N): por[R.blo[s]].append(s)
    if (L := sorted({R.al[s] for s in R.raiz} - livre)): e.append("começam depois de uma chave: " + ", ".join(L))
    if (L := [n for n, c in R.chave.items() if not c["aberta"] and (v := [s for s in por.get(n, ()) if c["no"] in (R.n1[s], R.n2[s]) and R.n1[s] != R.n2[s]]) and not any(R.up[s] == c["no"] for s in v)]): e.append("%d chaves com o sentido virado: %s" % (len(L), ", ".join(L[:8])))
    if (L := [R.vid[s] for s in range(R.N) if R.pai[s] is not None and f(s) == 3 and f(R.pai[s]) == 1]): e.append("%d vãos trifásicos depois de um monofásico: %s" % (len(L), ", ".join(map(str, L[:8]))))
    if (n := sum(1 for s in range(R.N) if R.pai[s] is not None and R.al[R.pai[s]] == R.al[s] and R.classe[s] < R.classe[R.pai[s]])): e.append("%d vãos em que a classe volta (T3 para T2, ou T2 para T1) no sentido da ponta" % n)
    if R.sem_lig: e.append("pedaços sem ligação: %s" % R.sem_lig)
    return e
