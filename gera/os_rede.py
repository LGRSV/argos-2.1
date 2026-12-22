"""Passo 4 - OS na rede: lê a OS_STATUS e acha os vãos de cada OS, do ativo inicial ao final ou até o fim do ramal.
Um caminho só para faixa, inspeção e manutenção. As regras para leigo estão em fluxograma/regras.js (faixa, insp, gerada, exec, caminho).
A NAE não sai daqui: ela vem só da Crítica (passo 5)."""
import collections, datetime as dt, math, os, re
import numpy as np
import gis as G

RE_FINAL = re.compile(r"(?:FINAL|FIM)\s+D[OAE]S?\s+(?:RA[MN]+[AE]L|RAMAIS|REDE|LINHA|TRECHO|CIRCUITO|ALIMENTADOR)|ATE\s+(?:O|A)?\s*(?:FINAL|FIM)\b(?!\s+D[AO]\s+(?:CHAVE|RELIGADOR|TRAFO|TRANSFORMADOR))")
RE_KM = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:KM|QUIL[OÔ]METROS?)"); RE_M = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:M|MTS?|METROS)\b(?!\s+(?:DE|DA)\s+LARGURA)")
RE_COD = re.compile(r"(?<![\d/])(?<!LD)(?<!AL)(?<!PS)(\d{6,10})(?![\d/])|(?<!\d)(\d{3}R\d{3}|\d[A-Z0-9]{3}RL\d{3})(?!\d)"); RE_SE = re.compile(r"\d{3}R\d{3}|\d[A-Z0-9]{3}RL\d{3}")      # o segundo é o religador da subestação
RE_NAO = re.compile(r"(OBRA|O\.S\.?|OS|N[º°O]\.?|GPS:?|SS|PROTOCOLO|DESLIGAMENTO|PROGRAMADO)\s*[:\-]?\s*$")
RE_PARCIAL = re.compile(r"ESPELHO|PAGAMENTO|MEDICAO|CONTABILIZA|PARCIAL|REFERENTE A OS|B\.I"); RE_MAE = re.compile(r"\b((?:ETO|DLP|LLE|ENC)[- ][A-Z]{2,4}[- ][A-Z0-9]{2,6}|(?:ETO|DLP|LLE|ENC)-[A-Z0-9-]+)\s*0*(\d{1,6})\s*[/-]\s*(\d{4})"); RE_ACERTO = re.compile(r"REAJUSTE|DIVERGENCIA\s+DE\s+PAGAMENTO"); RE_ATE = re.compile(r"\bATE\b"); RE_POSTE = re.compile(r"FIM\s+DE\s+LINHA\s*\(?\s*POSTE\s+(\d{4,9})"); RE_OS = re.compile(r"\bO\.?\s?S\.?\s*0*(\d{1,6})\s*[/-]\s*(20\d{2})")
CHAVES = ("FU", "CF", "FR", "RD", "IS", "CT")
sem0 = lambda s: (re.sub(r"[^0-9A-Z]", "", str(s or "").upper()).lstrip("0") or "0") if re.sub(r"[^0-9A-Z]", "", str(s or "").upper()).isdigit() else re.sub(r"[^0-9A-Z]", "", str(s or "").upper())


def especiais():
    """Reguladores, capacitores e reatores do GIS: (código, número, alimentador, (x, y), tipo). Só servem para achar o lugar do serviço."""
    c = G.base("rede_gsa_complementares.gpkg"); return [(i, n, al or "", G.geom(g)[0][0], tipo) for t, tipo in (("reguladores", "RG"), ("regulacao_banco_capacitor", "BC"), ("regulacao_reatores", "RT")) for i, n, al, g in c.execute('select Id, Name, Alimentador, geom from "%s" where Estado<>\'Removed\'' % t) if g and n]


class Achador:
    """Anda na rede. Só desce, nunca sobe em direção à subestação, e nunca passa do ativo final."""
    sem0 = staticmethod(sem0)

    def __init__(self, R, trafos):
        self.R = R; self.num, self.id, self.fim8 = collections.defaultdict(list), {}, collections.defaultdict(list); self.sai = collections.defaultdict(list); self.no_poste = collections.defaultdict(set)
        from scipy.spatial import cKDTree
        L = [(t[0], t[1], t[2], t[5], "TR") for t in trafos] + especiais(); ns = list(R.adj); T = cKDTree(np.array([R.xy[n] for n in ns])); d, k = T.query(np.array([t[3] for t in L]), distance_upper_bound=30)
        for n, c in R.chave.items():
            self.id[str(c["id"])] = c["no"]                        # a chave aberta tem dois lados, um em cada alimentador
            for no in {c["no"]} | ({ns[i] for i in T.query_ball_point(c["xy"], 15)} if c["aberta"] else set()):
                for al in {R.al[s] for s in R.adj.get(no, ())} or {c["al"]}: self.num[sem0(n)].append((no, c["tipo"], al, c["aberta"], n))
            for al in re.split(r"\s*,\s*", c["al"] or ""): self.fim8[al, False, n.zfill(10)[-8:]].append(sem0(n))
        for (i, n, al, _, tipo), dd, kk in zip(L, d, k):
            if dd <= 30: self.num[sem0(n)].append((ns[kk], tipo, al, False, n)); self.id[str(i)] = ns[kk]; self.fim8[al, True, n.zfill(10)[-8:]].append(sem0(n))
        for s in range(R.N):
            if R.n1[s] != R.n2[s]: self.sai[(R.al[s], R.up[s])].append(s)
        for n, ps in R.postes_no.items():
            for p in ps: self.no_poste[p].add(n)
        T0 = cKDTree(np.array([R.xy[n] for n in ns])); self.na = collections.defaultdict(set)
        for i, j in T0.query_pairs(.05): self.na[ns[i]].add(ns[j]); self.na[ns[j]].add(ns[i])      # os dois lados da chave aberta ficam no mesmo ponto
        self.nome = {sem0(n): n for n in R.chave}; self.abre = {}
        for s in R.ordem:                                          # primeiro vão depois de cada chave
            if R.disp[s]: self.abre.setdefault(R.disp[s], s)

    def saidas(self, n, bloco, al):
        ss = list(self.sai.get((al, n), ()))
        return [s for s in ss if self.R.blo[s] == bloco] or ss if bloco else ss

    def abaixo(self, ini, mesmo_bloco=False):
        R, out, p = self.R, set(), list(ini); d0 = min((R.dist[s] - R.m[s] for s in p), default=0); faca = lambda f: R.chave.get(R.blo[f], {}).get("tipo") in ("RD", "CF", "CT")
        while p:
            s = p.pop()
            if s in out: continue
            out.add(s); p.extend(f for f in R.filhos[s] if not mesmo_bloco or R.blo[f] == R.blo[s] or R.dist[s] - d0 <= 15 and faca(f))
        return out

    def certo(self, k, al):
        """Código de hoje. O ativo trocado mantém o final do número (fusível 03 que virou religador 33, trafo 57 que virou 53): se o da OS não existe mais,
        ou se a chave ficou aberta no cadastro ao lado da nova, vale o de mesmo final no alimentador. Com mais de um em lugares diferentes, não adivinha."""
        C = self.R.chave; nome = self.nome.get(k); velha = nome and C[nome]["aberta"] and C[nome]["tipo"] != "RD"      # religador aberto é ligação de verdade entre alimentadores, não é chave trocada
        if not k.isdigit() or len(k) < 9 or k in self.num and not velha: return k
        z = k.zfill(10); q = [i for x in dict.fromkeys([al] + re.split(r"\s*,\s*", velha and C[nome]["al"] or al)) for i in self.fim8.get((x, z[0] == "5", z[-8:]), ()) if i != k]; q = list(dict.fromkeys(q)); ch = lambda i: C.get(self.nome.get(i))
        if velha: q = [i for i in q if ch(i) and not ch(i)["aberta"] and math.dist(ch(i)["xy"], C[nome]["xy"]) < 30]
        q = [i for i in q if i == "3" + k] or [i for i in q if ch(i) and not ch(i)["aberta"]] or q
        if len(q) > 1 and all(ch(i) and math.dist(ch(i)["xy"], ch(q[0])["xy"]) < 60 for i in q): q = [min(q, key=lambda i: (("RD", "FR", "FU", "IS", "CF", "CT").index(ch(i)["tipo"]) if ch(i)["tipo"] in CHAVES else 9, i))]      # religador e as facas dele têm o mesmo final
        return q[0] if len(q) == 1 else k

    def ativo(self, k, al):
        k = self.certo(k, al); cs = self.num.get(k)
        if not cs: return self.da_se(k, al) if RE_SE.fullmatch(k) and al in self.R.fonte else None
        n, tipo, a, aberta, nome = sorted(cs, key=lambda c: (c[2] != al, not self.sai.get((c[2], c[0])), c[0]))[0]; ali = [x for x, _ in collections.Counter(self.R.al[s] for s in self.R.adj.get(n, ())).most_common()]
        a = al if al in ali else next((x.strip() for x in (a or "").split(",") if x.strip() in ali), ali[0] if ali else al); return n, tipo, self.bloco(n, nome, a) if tipo in CHAVES else None, aberta, a

    def da_se(self, k, al):
        """Religador de dentro da subestação, que não está no GIS. Se ela é a do alimentador, é a saída dele; se é outra, o ponto da rede dele mais perto de onde saem os alimentadores dela, até 2 km."""
        R = self.R; dela = [a for a in R.fonte if (a[4:7] == k[-3:] if k[3] == "R" else R.se_al.get(a) == k[:4])]
        if al in dela or not dela: return R.fonte[al][0], "DJ", None, False, al
        P = [R.xy[R.fonte[a][0]] for a in dela if R.fonte[a][0] in R.xy]; d, n = min(((math.dist(R.xy[R.n2[s] if R.up[s] == R.n1[s] else R.n1[s]], p), R.n2[s] if R.up[s] == R.n1[s] else R.n1[s]) for s in R.por_al[al] for p in P), default=(9e9, None))
        return (n, "SE", None, False, al) if d <= 2000 else None

    def bloco(self, n, nome, al):
        """Ramo que a chave alimenta: o dela; senão o da chave do mesmo conjunto (a by-pass e o religador têm o mesmo final de número)."""
        R = self.R; ss = self.saidas(n, None, al)
        if R.cabeca.get(nome) == n and any(R.blo[s] == nome for s in ss): return nome
        bs = sorted({R.blo[s] for s in ss if R.blo[s] and R.cabeca.get(R.blo[s]) == n}); igual = lambda b: next((i for i in range(10) if b.zfill(10)[-1 - i] != nome.zfill(10)[-1 - i]), 10)
        return max(bs, key=igual) if bs else None

    def subida(self, s):
        L = []
        while s is not None: L.append(s); s = self.R.pai[s]
        return L

    def entre(self, a, b, al):
        """Caminho na rede entre dois pontos do mesmo alimentador."""
        R = self.R; toca = lambda n: any(R.al[s] == al for s in R.adj.get(n, ()))
        if not toca(a) or not toca(b): return None                 # um dos dois está em outro alimentador
        chega = lambda n: next((s for s in R.adj.get(n, ()) if R.al[s] == al and R.up[s] != n), None); ca, cb = self.subida(chega(a)), self.subida(chega(b))
        if ca and cb and R.up[ca[-1]] != R.up[cb[-1]]: return None
        return sorted(set(ca) ^ set(cb))

    def cruza(self, a, b):
        """Menor caminho entre dois pontos passando pelas chaves abertas."""
        import heapq
        R = self.R; h, veio, i = [(0.0, 0, a, None, None)], {}, 1
        while h:
            d, _, n, s, p = heapq.heappop(h)
            if n in veio: continue
            veio[n] = s, p
            if n == b:
                o = []
                while n is not None: s, n = veio[n]; o += [s] if s is not None else []
                return sorted(o)
            if d > 250000: return None
            for s in R.adj.get(n, ()): heapq.heappush(h, (d + R.m[s], i, R.n2[s] if R.n1[s] == n else R.n1[s], s, n)); i += 1
            for m in self.na.get(n, ()): heapq.heappush(h, (d, i, m, None, n)); i += 1

    def perto(self, base, metros, ja=()):
        R, out, soma = self.R, [], sum(self.R.m[s] for s in ja)
        for s in sorted(base, key=lambda s: R.dist[s]):
            if soma >= metros: break
            if s not in ja: out.append(s); soma += R.m[s]
        return out

    def trifasicos(self, n, vs):
        R = self.R; ok = {s for s in vs if len(set(R.fase[s].upper()) & set("ABC")) == 3}; out, p, vis = set(), [n], {n}
        while p:
            x = p.pop()
            for s in R.adj.get(x, ()):
                if s in ok and s not in out:
                    out.add(s); o = R.n2[s] if R.n1[s] == x else R.n1[s]
                    if o not in vis: vis.add(o); p.append(o)
        return out

    def acha(self, al, desc, elemento, estrutura, ponto=False):
        """OS -> (vãos, como foi achada, km escrito na OS, ativo inicial, ativo final, avisos)."""
        R = self.R; m = RE_KM.search(desc); q = RE_M.search(desc) if not m else None; met = float(m[1].replace(",", ".")) * 1000 if m else float(q[1].replace(",", ".")) if q else None; km = round(met / 1000, 2) if met else None; av = []
        est = estrutura[4:] if estrutura.startswith("190-") else None; en = self.id.get(est) if est else None; pos = self.no_poste.get(est, ()) if est else ()
        if en is None and pos: en = next((n for n in sorted(pos) if any(R.al[s] == al for s in R.adj.get(n, ()))), next(iter(sorted(pos))))
        elem = self.ativo(sem0(elemento), al) if elemento else None
        if ponto:
            ss = {s for n in ([self.id[est]] if est in self.id else pos) for s in R.adj.get(n, ())} or set(R.adj.get(elem[0], ()) if elem else ())
            return [s for s in ss if R.al[s] == al] or list(ss), "no poste da OS" if ss else "sem localização", km, estrutura or elemento, None, av
        cods, vis, falta = [], set(), []
        for x in RE_COD.finditer(desc):
            if RE_NAO.search(desc[max(0, x.start() - 12):x.start()]): continue
            k = self.certo(sem0(x[1] or x[2]), al); a = self.ativo(k, al)
            if not a: falta.append(x.start())
            elif k not in vis: vis.add(k); cods.append((k, a, x.start()))
        tri = bool(re.search(r"TODA\s+(?:A\s+)?REDE\s+TRIF", desc)); fp = RE_POSTE.search(desc); fp = fp and next((n for n in sorted(self.no_poste.get(fp[1], ())) if any(R.al[s] == al for s in R.adj.get(n, ()))), None); f = RE_FINAL.search(desc) if fp is None else None; at = f or RE_ATE.search(desc); corte = at.start() if at else len(desc); antes, depois = ([(k, a) for k, a, p in cods if (p < corte) == q] for q in (True, False)); depois += [("poste " + RE_POSTE.search(desc)[1], (fp, "PO", None, False, al))] if fp is not None else []
        pelo = [(sem0(elemento), elem)] if elem else [(al, (R.fonte[al][0], "DJ", None, False, al))] if elemento == al and al in R.fonte else []; poste = [(estrutura, (en, "PO", None, False, next((R.al[s] for s in R.adj.get(en, ()) if R.al[s] == al), next((R.al[s] for s in R.adj.get(en, ())), al))))] if en is not None else []; chute = False
        if f: ini = antes or any(p < corte for p in falta) and elem and pelo or depois[:1] or elem and pelo or poste
        elif (antes or not depois) and not (falta and cods and falta[0] < cods[0][2] and re.search(r"\bENTRE\b.{0,20}$", desc[:falta[0]])): ini = antes + depois or elem and pelo or poste
        else:                                                      # a OS diz até onde foi, mas o começo não está no GIS: vale o ELEMENTO e, sem ele, o poste. A chave final nunca vira começo
            depois = antes + depois; c = [x for x in pelo if self.certo(x[0], al) not in vis] or poste; chute = True; ini = c + depois if c else []
        if not ini and depois: return [], "sem localização", km, None, ", ".join(k for k, _ in depois), ["o ativo inicial da OS não existe no GIS"]
        if not ini: return [], "sem localização", km, None, None, ["nenhum ativo da OS existe no GIS"]
        if f:
            out = set()
            for k, (n, tp, b, aberta, a) in ini:
                js = self.abaixo(self.saidas(n, b, a)); ramos = [self.abaixo([s]) for s in self.saidas(n, None, a)]; dif = lambda v: abs(math.log(max(sum(R.m[s] for s in v), 1.0) / met))
                if met and len(ramos) > 1 and (b is None and len(ini) == 1 and sum(R.m[s] for s in js) > 2.5 * met or b and sum(R.m[s] for s in js) < .5 * met):
                    r = min(ramos, key=dif)
                    if dif(r) < dif(js): js = r; av.append("ramal escolhido pelo km")
                if not js: av.append("o ativo inicial está na ponta da rede"); continue
                out |= self.trifasicos(n, js) if tri else js
            return sorted(out), "do ativo inicial até o fim do ramal" if out else "sem localização", km, ", ".join(k for k, _ in ini), "fim do ramal", av
        k0, (n0, tp0, b0, ab0, a0) = ini[0]
        if len({x[1][0] for x in ini}) > 1:
            out = set()
            for k, a in ini[1:]: out |= set(self.entre(n0, a[0], a0) or (self.entre(n0, a[0], a[4]) if a[4] != a0 else None) or ())
            fim = ", ".join(k for k, _ in ini[1:])
            if met and len(ini) == 2 and not .8 <= sum(R.m[s] for s in out) / met <= 1.25:      # não bate: tenta passar pela chave aberta, pelos dois lados de cada chave
                l = lambda k, a: {a[0]} | {c[0] for c in self.num.get(k, ()) if c[3]}; q = [x for x in (self.cruza(i, j) for i in l(*ini[0]) for j in l(*ini[1])) if x and .8 <= sum(R.m[s] for s in x) / met <= 1.25]
                if q: return min(q, key=lambda x: abs(sum(R.m[s] for s in x) - met)), "do ativo inicial ao final, passando pela chave aberta", km, k0, fim, av
            if not out: return (self.perto(self.abaixo(self.saidas(n0, b0, a0)), met), "do ativo até completar os km", km, k0, None, ["o ativo final está em outra rede"]) if met else ([], "sem localização", km, k0, fim, ["ativos em redes separadas"])
            como = "do ativo inicial ao final"
            if met and sum(R.m[s] for s in out) < .67 * met:       # "toda a rede": completa só com o que fica entre o inicial e o final
                base = self.abaixo(self.saidas(n0, b0, a0))
                for k, a in ini[1:]: base -= self.abaixo(self.saidas(a[0], a[2], a[4]))
                ex = self.perto(self.trifasicos(n0, base) if tri else base, met, out); out |= set(ex); como += ", com os ramais do meio" if ex else ""
            if chute and met and not .5 <= sum(R.m[s] for s in out) / met <= 2: return [], "sem localização", km, k0, fim, ["o ativo inicial da OS não existe no GIS, e os km não batem com o caminho a partir do " + ("elemento" if c[0][0] != estrutura else "poste")]
            return sorted(out), como, km, k0, fim, av
        if met: b = self.abaixo(self.saidas(n0, b0, a0)); t = self.perto(self.trifasicos(n0, b), met) if tri else []; return t + self.perto(b, met, t), "do ativo até completar os km", km, k0, None, av
        return sorted(self.abaixo(self.saidas(n0, b0, a0), True)), "do ativo até a próxima chave", km, k0, None, av


def le_base(arq, X):
    """OS_STATUS sem linha repetida (equipe + número) e sem cancelada."""
    import pandas as pd
    d = pd.read_parquet(arq, columns=["NUMERO_OS", "TASK", "PREVIOUSTASK", "DESCRICAO_OS", "ALIMENTADOR", "CODEQUIPE", "EQUIPE_EXECUTORA", "DATA_CRIACAO", "INICIO_EXEC", "FIM_EXEC", "DATA_LIMITE", "DESCESQUEMA", "SITUACAO", "ESTRUTURA", "ELEMENTO", "NUM_OBRA"])
    for c in ("DATA_CRIACAO", "INICIO_EXEC", "FIM_EXEC", "DATA_LIMITE"): d[c] = pd.to_datetime(d[c], errors="coerce")
    d["num"] = d.NUMERO_OS.fillna("").str.replace(r"\s+", " ", regex=True).str.strip(); d = d.sort_values(["FIM_EXEC", "DATA_CRIACAO"], ascending=False, na_position="last").drop_duplicates("num")
    return d[d.SITUACAO != "CANCELADA"].reset_index(drop=True)


def data_do_servico(ini, fim, criada, lote):
    """Fim da execução; se veio mais de 60 dias depois do início, foi fechamento em lote e vale o início."""
    import pandas as pd
    if pd.isna(fim): return None
    if pd.isna(ini) or not pd.isna(criada) and (criada - ini).days > 365: return fim.date()
    return ini.date() if (fim - ini).days > lote else fim.date()


def faixa(R, A, d, X):
    """OS de limpeza de faixa com os vãos de cada uma. feita = conta como limpeza."""
    F = X["faixa"]; d = d[d.DESCESQUEMA.isin(F["esquemas"])]; L = []; als = set(R.al)
    for r in d.itertuples():
        u = re.sub(r"\s+", " ", G.sem_acento(r.DESCRICAO_OS)); insp = u.startswith("VEGETACAO >"); ex = r.SITUACAO == "EXECUTADA"
        if insp and ex and not str(r.NUM_OBRA or "").strip("0. "): continue
        dia = data_do_servico(r.INICIO_EXEC, r.FIM_EXEC, r.DATA_CRIACAO, F["fechamento_em_lote_dias"]) if ex else None
        if ex and (not dia or dia.year < F["desde"]): continue
        eq = r.num.split(" ")[0]; mae = [f"{x[1].replace(' ', '-')} {int(x[2]):06d}/{x[3]}" for x in RE_MAE.finditer(u)] + [f"{eq} {int(x[1]):06d}/{x[2]}" for x in RE_OS.finditer(u)] if RE_PARCIAL.search(u) else []      # sem a sigla da equipe, é a da própria OS
        al = r.ALIMENTADOR or ""; al = al if al in als else next((x for x in re.findall(r"\b[AL][LD]\d{8}\b", u) if x in als), al)      # a OS traz a subestação no lugar do alimentador: vale o que está no texto
        L.append(dict(os=r.num, eq=eq, al=al, dia=dia, criada=r.DATA_CRIACAO.date() if r.DATA_CRIACAO == r.DATA_CRIACAO else None, sit="feita" if ex and eq in F["equipes"] else "outra equipe" if ex else "pendente" if "REPROGRAM" in r.SITUACAO else "criada",
                      mae=mae, u=u, el=r.ELEMENTO or "", es=r.ESTRUTURA or "", ponto=insp or "VEGETACAO >" in u and not RE_KM.search(u)))
    por = {o["os"]: o for o in L}
    for o in L: o["mae"] = next((x for x in o["mae"] if x in por and x != o["os"] and str(por[x]["criada"]) <= str(o["criada"]) and (por[x]["al"] == o["al"] or x.split(" ")[0] != o["eq"] or RE_MAE.search(o["u"]))), None)      # OS de pagamento ou medição fica dentro da principal, se a principal existe
    for o in L:                                                    # duas que citam uma à outra: a mais antiga é a principal
        c = [o["os"]]
        while (m := por[c[-1]]["mae"]) and m not in c: c.append(m)
        if m: por[min(c[c.index(m):], key=lambda x: (str(por[x]["criada"] or "9999"), x))]["mae"] = None
    for o in L:
        o["parcial"] = bool(o["mae"])
        if o["mae"]: o["vaos"], o["como"], o["km"], o["ini"], o["fim"], o["av"] = [], "dentro da OS " + o["mae"], None, None, None, []
        elif RE_ACERTO.search(o["u"]) and "FAIXA DE APROXIMADAMENTE" not in o["u"]: o["vaos"], o["como"], o["km"], o["ini"], o["fim"], o["av"] = [], "acerto de pagamento, sem trecho", None, None, None, ["Revisar: a OS é de acerto de pagamento"]
        else: o["vaos"], o["como"], o["km"], o["ini"], o["fim"], o["av"] = A.acha(o["al"], o["u"], o["el"], o["es"], o["ponto"])
        k = collections.Counter()
        for s in o["vaos"]: k[R.classe[s]] += R.m[s]
        o["m"] = {c: round(v) for c, v in k.items()}; o["km_rede"] = round(sum(k.values()) / 1000, 2)
        if o["km"] and not o["mae"] and not .67 <= o["km_rede"] / o["km"] <= 1.5: o["av"].append(("Revisar: a OS diz %s km e a rede deu %s" % (o["km"], o["km_rede"])).replace(".", ","))
        del o["u"], o["el"], o["es"]
    ult = [None] * R.N                                             # última limpeza de cada vão
    for i, o in enumerate(L):
        if o["sit"] == "feita":
            for s in o["vaos"]:
                if ult[s] is None or o["dia"] > L[ult[s]]["dia"]: ult[s] = i
    return L, ult


def soma(R, vaos):
    k = collections.Counter()
    for s in vaos: k[R.classe[s]] += R.m[s]
    return {c: round(v) for c, v in k.items()}


def inspecao(R, A, d, X):
    """OS executadas das equipes IN, de 2022 em diante, sem as de subestação. Vai do ativo inicial até as próximas chaves;
    se for o alimentador inteiro, cobre ele todo; conserto feito pela equipe IN pinta só os vãos do poste."""
    I = X["inspecao"]; q = d[d.num.str.split(" ").str[0].str.contains(I["equipes_com"], regex=False) & ~d.DESCESQUEMA.fillna("").str.rstrip().str.upper().str.endswith("- SE")]; L, por = [], collections.defaultdict(list)
    for s in range(R.N): por[R.al[s]].append(s)
    for r in q.itertuples():
        ex = r.SITUACAO == "EXECUTADA"; dia = data_do_servico(r.INICIO_EXEC, r.FIM_EXEC, r.DATA_CRIACAO, 60) if ex else None; cr = r.DATA_CRIACAO.date() if r.DATA_CRIACAO == r.DATA_CRIACAO else None
        if ex and (not dia or dia.year < I["desde"]) or not ex and (not cr or cr.year < I["desde"]): continue
        al, t = r.ALIMENTADOR or "", G.sem_acento(r.DESCESQUEMA); insp = t.startswith("INSP")
        if not ex: v, como = [], "aberta"
        elif insp and r.ELEMENTO == al: v, como = por.get(al, []), "alimentador inteiro"
        elif r.ELEMENTO == al: v, como = [], "sem ponto na OS"
        else: v, como = A.acha(al, "", r.ELEMENTO or "", r.ESTRUTURA or "", not insp)[:2]
        L.append(dict(os=r.num, task=str(r.TASK or "").split(".")[0], al=al, dia=dia, criada=cr, tipo=re.sub(r"^INSP\s*-\s*(INSPECAO\s+)?", "", t), insp=insp, vaos=v, como=como, ini=r.ELEMENTO or "", m=soma(R, v)))
    ult = [None] * R.N
    for i, o in enumerate(L):
        for s in o["vaos"]:
            if ult[s] is None or o["dia"] > L[ult[s]]["dia"]: ult[s] = i
    return L, ult


def geradas(R, A, d, INSP, base):
    """OS de manutenção que nasceram de uma inspeção: a tarefa anterior da OS é a tarefa da inspeção."""
    mae = {o["task"]: i for i, o in enumerate(INSP) if o["insp"] and o["task"]}; ant = d.PREVIOUSTASK.fillna("").astype(str).str.split(".").str[0]; q = d[ant.isin(mae) & ~d.DESCESQUEMA.fillna("").str.startswith("INSP")]; L = []
    for r in q.itertuples():
        i = mae[str(r.PREVIOUSTASK).split(".")[0]]; ex = r.SITUACAO == "EXECUTADA"; lim = r.DATA_LIMITE.date() if r.DATA_LIMITE == r.DATA_LIMITE else None; dia = (r.FIM_EXEC if r.FIM_EXEC == r.FIM_EXEC else r.INICIO_EXEC); dia = dia.date() if ex and dia == dia else None
        sit = ("sem prazo" if not lim else "no prazo" if not dia or dia <= lim else "fora do prazo") if ex else "vencida" if lim and lim < base else "a fazer"; p = (r.ALIMENTADOR or "", r.ELEMENTO or "", r.ESTRUTURA or ""); v = A.acha(p[0], "", p[1], p[2], True)[0]; no = no_do(R, A, p, v) if v else None
        L.append(dict(os=r.num, insp=i, al=p[0], tipo=(r.DESCESQUEMA or "").strip(), sit=sit, dia=dia, lim=lim, vao=vao_do(R, A, p[0], no, p[1]) if v else None, no=no, el=p[1]))
    return L


EQ_DMSL = re.compile(r"^ETO-(SE|TL|TELE|LT|PROT|AUTOM|LD-?(AR|PA|GU)(\d|$))")


def departamento(exe, tipo, eq, desc):
    """Para na primeira que servir: DMSL, DEOP, outra equipe executora (DCMD) e, sem equipe executora, o código da equipe."""
    exe = (exe or "").upper()
    if "DMSL" in exe or tipo.upper().startswith("DMSL"): return "DMSL"
    if exe == "DEOP" or "NAE DEOP" in desc: return "DEOP"
    if exe: return "DCMD"
    return "DEOP" if eq.startswith("ETO-OP") else "DMSL" if EQ_DMSL.match(eq) else "DCMD"


def executadas(R, A, d, X, ja=()):
    """Manutenção feita (MC, MP e DMSL) no ativo onde foi feita. OS espelho conta uma vez. Limpeza de faixa e o que já está na inspeção (ja) ficam na camada deles."""
    t = d.DESCESQUEMA.fillna(""); q = d[(d.SITUACAO == "EXECUTADA") & (t.str.match(r"^M[CP] - ") | t.str.upper().str.startswith("DMSL - ") & ~t.str.upper().str.contains("COMISSIONAMENTO")) & ~t.isin(X["faixa"]["esquemas"])]; L, vis, onde = [], set(), {}; par = collections.defaultdict(list)
    for r in q.itertuples():
        dia = r.FIM_EXEC if r.FIM_EXEC == r.FIM_EXEC else r.INICIO_EXEC
        if dia != dia or dia.year < 2022: continue
        if r.num in ja: continue
        desc = r.DESCRICAO_OS or ""; k = (r.DESCESQUEMA, r.ESTRUTURA or r.ELEMENTO, dia.date(), desc)
        if desc and k in vis: continue
        if k[1] and r.INICIO_EXEC == r.INICIO_EXEC and r.FIM_EXEC == r.FIM_EXEC and (r.INICIO_EXEC.time(), r.FIM_EXEC.time()) != (dt.time(), dt.time()):      # a distribuidora e a contratada escrevem a mesma OS de jeitos diferentes: vale tipo, ativo, início e fim até o segundo
            eqs = par[k[0], k[1], r.INICIO_EXEC, r.FIM_EXEC]; eq = r.num.split(" ")[0]; ids = set(re.findall(r"\b\d{7,9}\b", desc))
            if any(e != eq and not (ids and i and not ids & i) for e, i in eqs): continue      # textos que citam postes ou SS diferentes são serviços diferentes
            eqs.append((eq, ids))
        vis.add(k); p = (r.ALIMENTADOR or "", r.ELEMENTO or "", r.ESTRUTURA or "")
        if p not in onde: v = A.acha(p[0], "", p[1], p[2], True)[0]; no = no_do(R, A, p, v) if v else None; onde[p] = (vao_do(R, A, p[0], no, p[1]), no) if v else None
        o = onde[p]; L.append((r.num, r.DESCESQUEMA.strip(), departamento(r.EQUIPE_EXECUTORA, r.DESCESQUEMA, r.num.split(" ")[0], desc), dia.date(), p[0], o[0] if o else None, o[1] if o else None, p[1]))
    return L


def vao_do(R, A, al, no, el):
    """Vão que responde por um serviço ou ocorrência num ponto. Uma regra só para NAE, manutenção e OS gerada (João, 17/12: o ativo segue a classe que ele abre):
    no poste do religador ou do fusível vale o trecho que ele abre; no resto, o vão que alimenta o ponto."""
    nome = A.nome.get(A.certo(sem0(el), al)) if el else None; s = A.abre.get(nome); lado = lambda n: R.postes_no.get(n) or set()
    if s is not None and (R.chave[nome]["no"] == no or lado(R.chave[nome]["no"]) & lado(no)): return s
    return min(R.adj.get(no, ()), key=lambda s: (R.al[s] != al, R.up[s] == no, s), default=None)


def no_do(R, A, p, v):
    """Ponto exato do serviço: o nó do ativo ou do poste da OS; senão, a ponta do vão."""
    n = A.id.get(p[2][4:]) if p[2].startswith("190-") else None
    if n is None and p[2].startswith("190-"): n = next(iter(sorted(A.no_poste.get(p[2][4:], ()))), None)
    if n is None: a = A.ativo(sem0(p[1]), p[0]) if p[1] else None; n = a[0] if a else None
    return n if n is not None and n in R.xy else R.n1[v[0]]
