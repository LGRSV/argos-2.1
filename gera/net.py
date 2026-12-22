"""Passo 7d - Rede vão a vão de cada alimentador (net/), para escolher trecho, parte e caminho ponto a ponto na tela.
Os vãos vêm do disjuntor para a ponta. p = quantos vãos antes está o vão de cima (0 = começo); g = pontos novos do vão,
a partir da ponta do vão de cima; m = metros x 10; t = trecho; o = poste da ponta; d = ativos na entrada do vão; l e n = última
limpeza e última inspeção (corridas de valor e quantidade); x, y e z = vãos de cada OS de faixa, de cada
inspeção e de cada solicitação do aplicativo, em intervalos."""
import collections, json, os


def cod(v):
    v = ~(v << 1) if v < 0 else v << 1; o = ""
    while v >= 32: o += chr((32 | v & 31) + 63); v >>= 5
    return o + chr(v + 63)


def corrida(L):
    o = []
    for x in L:
        if o and o[-2] == x: o[-1] += 1
        else: o += [x, 1]
    return o


def faixas(ix):
    """Lista de vãos em intervalos [começo, quantos], para dizer curto que vãos cada OS atendeu."""
    o = []
    for i in sorted(ix):
        if o and o[-1][0] + o[-1][1] == i: o[-1][1] += 1
        else: o.append([i, 1])
    return [x for y in o for x in y]


def tudo(R, FX, ULT, IN, ULTI, pasta, PD=()):
    os.makedirs(pasta + "/net", exist_ok=True); pos = [0] * R.N; por = collections.defaultdict(list); no = collections.defaultdict(list); d8 = lambda L, k: int(L[k]["dia"].strftime("%Y%m%d")) if k is not None else 0
    for n, c in R.chave.items(): no[c["no"]].append(n)
    for r in R.raiz + R.ilha:                                     # primeiro o ramo mais comprido: a linha principal fica em sequência
        p = [r]
        while p:
            s = p.pop(); pos[s] = len(por[R.al[s]]); por[R.al[s]].append(s); p.extend(sorted(R.filhos[s], key=lambda f: R.dist[f] if not R.filhos[f] else 1e9))
    tam = 0; X, Y, W = (collections.defaultdict(dict) for _ in range(3))
    for L, Z in ((FX, X), (IN, Y), (PD, W)):
        for o in L:
            if not o["vaos"]: continue
            q = collections.defaultdict(set)
            for s in o["vaos"]: q[R.al[s]].add(pos[s])
            for al, ix in q.items(): Z[al][o["os"]] = faixas(ix)
    for al, S in por.items():
        P, T, G_, M_, O_, D_, fim = [], [], [], [], [], {}, {}
        for i, s in enumerate(S):
            q = R.pai[s]; g = [(round(a * 1e5), round(b * 1e5)) for a, b in (R.geo[s] if R.up[s] == R.n1[s] else R.geo[s][::-1])]; P.append(i - pos[q] if q is not None and R.al[q] == al else 0); a = fim[pos[q]] if P[-1] else (0, 0); e = ""
            if P[-1] and g[0] != a: e += "!"                      # a ponta não é a mesma do vão de cima (jumper): começa um desenho novo
            for x in (g if not P[-1] or g[0] != a else g[1:]): e += cod(x[0] - a[0]) + cod(x[1] - a[1]); a = x
            fim[i] = g[-1]; G_.append(e); T.append(R.trecho[s] + 1); M_.append(round(R.m[s] * 10)); O_.append((R.pp[s][1] if R.up[s] == R.n1[s] else R.pp[s][0]) or 0)
            ch = [n for n in no.get(R.up[s], ()) if al in R.chave[n]["al"]] if not (P[-1] and R.up[S[i - 1]] == R.up[s] if i else False) else []
            if ch: D_[i] = ch
        with open(f"{pasta}/net/{al}.json", "w", encoding="utf-8") as f: json.dump(dict(p=P, t=corrida(T), g=G_, m=M_, o=[int(x) if str(x).isdigit() else x for x in O_], d=D_, l=corrida([d8(FX, ULT[s]) for s in S]), n=corrida([d8(IN, ULTI[s]) for s in S]), x=X[al], y=Y[al], **({"z": W[al]} if al in W else {}), f="".join(str(len(set(R.fase[s].upper()) & set("ABC"))) for s in S)), f, separators=(",", ":"))
        tam = max(tam, os.path.getsize(f"{pasta}/net/{al}.json"))
    R.pos = pos; return len(por), round(sum(os.path.getsize(f"{pasta}/net/{x}") for x in os.listdir(pasta + "/net")) / 1e6, 1), tam // 1000
