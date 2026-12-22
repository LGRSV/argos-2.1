"""Passo 9 - TMAE: os atendimentos de emergência e o tempo de cada um. Cada número de ocorrência da base conta 1, seja coletiva ou de um consumidor só;
número repetido vale a primeira linha, com os meses em ordem (regra da v21 do diagnóstico). TMAE = soma dos minutos dividida pelos atendimentos.
O lugar sai dos arquivos da tela (al/, at/ e net/), igual à NAE: disjuntor no T1, religador e fusível no trecho que abrem, trafo e outros no trecho onde estão.
Consumidor não tem lugar: conta só no alimentador, na classe 0. Chave dos totais: 3P07v = classe 3, recorte P, julho, vegetação (o = outra causa). No mapa (tmae.pmtiles) a chave é classe + a (todos), p (MT no Painel),
v (vegetação) ou w (as duas coisas) + mês; em maiúscula vai a soma dos minutos, para a cor sair da média certa mesmo com pontos juntos.
O alimentador "" de tmae.json junta o que não tem alimentador na rede (subestação): sem ele a soma não dá o total."""
import collections, csv, glob, json, operator, os, re, sys
import critica as N, gis as G, mapa as M, servicos as SV

COL = "NUM_SEQ_OPER_ORIG_COS_TNT DTA_ORIG_TNT TIPO_INTER_KTI ABRANGÊNCIA COD_INS_TRF_TNT COD_ALIM_TNT DES_CAUSA_INTER_CAU DES_SUB_CAUSA_INTER_SCR IND_DIA_CRITICO TMP TMD TMA DES_ORIG_ORI COD_TIPO_CONCL_TNT".split()
TROCA = {" - especificar": "", "regularizado-": "regularizado: ", "nao-": "nao ", "rede s ": "rede sem ", "ilum. pub.": "iluminacao publica", " s/e ": " SE ", "/ medio": "/medio", ",reg": ", reg"}; SIGLA = set("at bt rd uc ip tc tp lt".split())
ACENTO = {G.sem_acento(w).lower(): w for w in "não aéreo árvore árvores atmosférica célula cubículo entrelaçado força fusível incêndio lâmina médio nível óleo padrões pássaro precária prévia própria próprias pública reforço secundária serviço subterrâneo".split()}; FIM = dict(cao="ção", sao="são", xao="xão")


def frase(t):
    """'NIVEL DE TENSAO' -> 'Nível de tensão'. Com ou sem acento na base, o nome é um só; a sigla fica em maiúscula."""
    t = " ".join(G.sem_acento(t).lower().split())
    for a, b in TROCA.items(): t = t.replace(a, b)
    t = re.sub("[a-z]+", lambda m: m[0].upper() if m[0] in SIGLA else ACENTO.get(m[0]) or m[0][:-3] + FIM.get(m[0][-3:], m[0][-3:]), t); return t[:1].upper() + t[1:]


def recorte(tipo, orig, concl, crit):
    """As cinco partes da v21, nesta ordem: I um consumidor só, B baixa tensão ou subestação, X improcedente, C dia crítico e P, o que sobra: 'MT no Painel TMAE'."""
    return "I" if tipo == "INDIVIDUAL" else "B" if orig != "DISTRIBUICAO AT PROPRIA" else "X" if concl.lstrip("0") == "4" else "C" if crit == "C" else "P"


def le(pasta, ano):
    """Uma linha por atendimento: as colunas de COL, com a data em número e TMP, TMD e TME no fim, em minutos inteiros que somam o TMA da base."""
    oc = {}; n = lambda s: float(s.replace(",", ".") or 0)
    for f in sorted(glob.glob(os.path.join(pasta, "TMAE_??%d.txt" % ano))):
        with open(f, encoding="cp1252", errors="replace", newline="") as h:
            r = csv.reader(h, delimiter=";", quoting=csv.QUOTE_NONE); c = [x.strip() for x in next(r)]; pega = operator.itemgetter(*map(c.index, COL))
            for x in filter(None, r):
                k, d, tipo, abr, cod, al, causa, sub, crit, tmp, tmd, tma, orig, concl = pega(x)
                if k in oc: continue
                p, q = n(tmp), n(tmp) + n(tmd); t = int(tma or round(q)); q = min(round(q), t); p = min(round(p), q)      # sem conclusão na base: vale o tempo até a chegada
                oc[k] = k, int(d[6:10] + d[3:5] + d[:2] + d[11:13] + d[14:16]), recorte(tipo, orig, concl, crit), abr, cod.lstrip("0"), al, causa, sub, int(crit == "C"), p, q - p, t - q      # a data vem 30-01-2026 ou 30/01/2026
    return list(oc.values())


def comeco(g):
    """Primeiro ponto de uma linha de net/ (o contrário de net.cod)."""
    o, v, s = [], 0, 0
    for x in map(ord, g):
        v |= (x - 63 & 31) << s; s += 5
        if x < 95: o.append((~(v >> 1) if v & 1 else v >> 1) / 1e5); v = s = 0
        if len(o) == 2: return o


def lugares(J, als):
    """{chave: (alimentador, [ativo, lat, lon, classe, trecho])}. A chave é o código sem o zero da frente ou, para o disjuntor, que fica no começo da rede, "DJ alimentador".
    Ativo trocado mantém o final do número (fusível 03 que virou religador 33, trafo 57 que virou 53): a segunda chave é o alimentador, se é trafo e os 8 últimos dígitos."""
    A = {}
    for al in als:
        tr = J("al/%s.json" % al)["tr"]; cl = {t[0]: t[2] for t in tr}; abre = {(t[3], t[2]): t[0] for t in tr}; d = "DJ " + al, 1
        for x in J("at/%s.json" % al):
            t = abre[x[0], x[4]] if x[4] else x[7]; p = A[x[0].lstrip("0")] = al, [x[0], x[5], x[6], cl[t], t]; k = al, x[1] == "TR", x[0][-8:]
            if x[4] or k not in A: A[k] = p
        if d in abre: A[d[0]] = al, [d[0], *comeco(J("net/%s.json" % al)["g"][0]), 1, abre[d]]
    return A


def lugar(A, tipo, abr, cod, al):
    """O código sem o zero da frente. Se ele não existe mais: primeiro o fusível 03 que virou 33 (3 + 310506076), que ganha de outro ativo com o mesmo final; depois a segunda chave."""
    return None if tipo == "I" else A.get("DJ " + al) if abr == "DJ" else A.get(cod) or A.get("3" + cod) or A.get((al, abr in ("TR", "TR PART"), cod.zfill(10)[-8:]))


def tudo(pasta, bases, ano):
    def J(f):
        f = os.path.join(pasta, f)
        if not os.path.exists(f): return []                        # alimentador sem ativo não tem at/
        with open(f, encoding="utf-8") as h: return json.load(h)
    ano = min(ano, max(int(f[-8:-4]) for f in os.listdir(bases) if re.fullmatch(r"TMAE_\d{6}\.txt", f)))      # em janeiro a base do ano novo ainda não chegou
    als = [a[0] for a in J("resumo.json")["als"]]; A = lugares(J, als); L, anos = [], {}
    for a in range(2023, ano + 1):
        q = le(bases, a); anos[a] = [len(q), *(sum(o[i] for o in q) for i in (-3, -2, -1))]
        if a >= ano - 1: L += q
    P = [lugar(A, *o[2:6]) for o in L]; foi = collections.defaultdict(collections.Counter)
    for o, p in zip(L, P): foi[o[5]][p[0] if p else o[5]] += bool(p)
    S = {al: dict(pt=[], tm=[]) for al in als}; I = {al: {} for al in als + [""]}; Q = {}; ip, causas, subs, par = {}, {}, {}, {}
    for (k, d, tipo, _, _, al, causa, sub, *t), p in zip(L, P):
        al = p[0] if p else al if al in S else foi[al].most_common(1)[0][0]; al = al if al in S else ""      # alimentador que saiu da rede: vai para onde os ativos dele estão hoje
        if (causa, sub) not in par: par[causa, sub] = causas.setdefault(frase(causa), len(causas)), subs.setdefault(frase(sub), len(subs)), "v" if "MEIO AMBIENTE" in G.sem_acento(causa) and N.VEG.match(G.sem_acento(sub)) else "o"
        c, s, v = par[causa, sub]; i = -1
        if p:
            i = ip.setdefault(p[1][0], len(S[al]["pt"]))
            if i == len(S[al]["pt"]): S[al]["pt"].append(p[1])
        if al: S[al]["tm"].append([k, d, tipo, c, s, *t[1:], i, t[0]])
        if d // 10 ** 8 == ano:
            x = I[al].setdefault("%d%s%02d%s" % (p[1][3] if p else 0, tipo, d // 10 ** 6 % 100, v), [0, 0, 0, 0])
            for j, m in enumerate((1, *t[1:])): x[j] += m
            if p:
                q = Q.setdefault(((p[1][1], p[1][2]), al), collections.Counter())
                for f in "a" + "p" * (tipo == "P") + "v" * (v == "v") + "w" * (tipo == "P" and v == "v"): h = "%d%s%02d" % (p[1][3], f, d // 10 ** 6 % 100); q[h] += 1; q[h.upper()] += sum(t[1:])
    a, b = SV.camada_pontos(Q, peso=lambda k: sum(n for h, n in k.items() if h[1] == "a")); M.fecha(pasta + "/tmae.pmtiles", {"tm": a, "tm0": b}); os.makedirs(pasta + "/tm", exist_ok=True)
    for al, x in S.items():
        x["tm"].sort(key=lambda r: -r[1])
        with open(f"{pasta}/tm/{al}.json", "w", encoding="utf-8") as f: json.dump(x, f, ensure_ascii=False, separators=(",", ":"))
    with open(pasta + "/tmae.json", "w", encoding="utf-8") as f: json.dump(dict(ano=ano, ate=max(o[1] for o in L) // 10 ** 4, causas=list(causas), subcausas=list(subs), al=I, anos=anos), f, ensure_ascii=False, separators=(",", ":"))
    return anos[ano][0], sum(p is not None for o, p in zip(L, P) if o[1] // 10 ** 8 == ano), round(sum(os.path.getsize(f"{pasta}/tm/{al}.json") for al in S) / 1e6, 1)


if __name__ == "__main__": print(tudo(sys.argv[1], sys.argv[2], int(sys.argv[3])))
