"""Passo 4 - OS na rede: lê a OS_STATUS e acha os vãos de cada OS, do ativo inicial ao final ou até o fim do ramal.
Um caminho só para faixa, inspeção e manutenção. As regras para leigo estão em fluxograma/regras.js (faixa, insp, gerada, exec, caminho).
A NAE não sai daqui: ela vem só da Crítica (passo 5)."""
import collections, datetime as dt, math, os, re
import numpy as np
import gis as G

RE_FINAL = re.compile(r"(?:FINAL|FIM)\s+D[OAE]S?\s+(?:RA[MN]+[AE]L|RAMAIS|REDE|LINHA|TRECHO|CIRCUITO|ALIMENTADOR)|ATE\s+(?:O|A)?\s*(?:FINAL|FIM)\b(?!\s+D[AO]\s+(?:CHAVE|RELIGADOR|TRAFO|TRANSFORMADOR))")
RE_KM = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:KM|QUIL[OÔ]METROS?)"); RE_M = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:M|MTS?|METROS)\b(?!\s+(?:DE|DA)\s+LARGURA)")
RE_COD = re.compile(r"(?<![\d/])(\d{6,10}|4[1-4]\dR\d{3})(?![\d/])"); RE_NAO = re.compile(r"(OBRA|O\.S\.?|OS|N[º°O]\.?|GPS:?|SS|PROTOCOLO|DESLIGAMENTO|PROGRAMADO)\s*[:\-]?\s*$")
RE_PARCIAL = re.compile(r"PAGAMENTO\s+PARCIAL|OS\s+(?:ESPELHO|PARCIAL)|MEDICAO\s+PARCIAL"); RE_MAE = re.compile(r"((?:ETO|DLP|LLE|ENC)-[A-Z0-9-]+)\s+(\d{6}/\d{4})")
CHAVES = ("FU", "CF", "FR", "RD", "IS", "CT")
sem0 = lambda s: (re.sub(r"[^0-9A-Z]", "", str(s or "").upper()).lstrip("0") or "0") if re.sub(r"[^0-9A-Z]", "", str(s or "").upper()).isdigit() else re.sub(r"[^0-9A-Z]", "", str(s or "").upper())


class Achador:
    """Anda na rede. Só desce, nunca sobe em direção à subestação, e nunca passa do ativo final."""

    def __init__(self, R, trafos):
        self.R = R; self.num, self.id = collections.defaultdict(list), {}; self.sai = collections.defaultdict(list); self.no_poste = collections.defaultdict(set)
        from scipy.spatial import cKDTree
        ns = list(R.adj); T = cKDTree(np.array([R.xy[n] for n in ns])); d, k = T.query(np.array([t[5] for t in trafos]), distance_upper_bound=30)
        for n, c in R.chave.items():
            self.id[str(c["id"])] = c["no"]                        # a chave aberta tem dois lados, um em cada alimentador
            for no in {c["no"]} | ({ns[i] for i in T.query_ball_point(c["xy"], 15)} if c["aberta"] else set()):
                for al in {R.al[s] for s in R.adj.get(no, ())} or {c["al"]}: self.num[sem0(n)].append((no, c["tipo"], al, c["aberta"], n))
        for t, dd, kk in zip(trafos, d, k):
            if dd <= 30: self.num[sem0(t[1])].append((ns[kk], "TR", t[2], False, t[1])); self.id[str(t[0])] = ns[kk]
        for s in range(R.N):
            if R.n1[s] != R.n2[s]: self.sai[(R.al[s], R.up[s])].append(s)
        for n, ps in R.postes_no.items():
            for p in ps: self.no_poste[p].add(n)
        self.raiz_ponte = {(a, n): rs for (a, n), rs in R.ponte.items()}; self.nome = {sem0(n): n for n in R.chave}; self.abre = {}
        for s in R.ordem:                                          # primeiro vão depois de cada chave
            if R.disp[s]: self.abre.setdefault(R.disp[s], s)

    def saidas(self, n, bloco, al):
        ss = list(self.sai.get((al, n), ())); [ss.extend(self.sai.get((al, r), ())) for r in self.raiz_ponte.get((al, n), ())]
        return [s for s in ss if self.R.blo[s] == bloco] or ss if bloco else ss

    def abaixo(self, ini, mesmo_bloco=False):
        R, out, p = self.R, set(), list(ini)
        while p:
            s = p.pop()
            if s in out: continue
            out.add(s); p.extend(f for f in R.filhos[s] if not mesmo_bloco or R.blo[f] == R.blo[s])
        return out

    def ativo(self, k, al):
        cs = self.num.get(k)
        if not cs: return None
        n, tipo, a, aberta, nome = sorted(cs, key=lambda c: (c[2] != al, c[0]))[0]; ali = [x for x, _ in collections.Counter(self.R.al[s] for s in self.R.adj.get(n, ())).most_common()]
        a = al if al in ali else next((x.strip() for x in (a or "").split(",") if x.strip() in ali), ali[0] if ali else al); return n, tipo, self.bloco(n, nome, a) if tipo in CHAVES else None, aberta, a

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
        cods, vis = [], set()
        for x in RE_COD.finditer(desc):
            k = sem0(x[1])
            if k in self.num and k not in vis and not RE_NAO.search(desc[max(0, x.start() - 12):x.start()]): vis.add(k); cods.append((k, x.start()))
        tri = bool(re.search(r"TODA\s+(?:A\s+)?REDE\s+TRIF", desc)); f = RE_FINAL.search(desc)
        ini = [(k, self.ativo(k, al)) for k, p in cods if not f or p < f.start()] or [(k, self.ativo(k, al)) for k, _ in cods[:1]] or ([(sem0(elemento), elem)] if elem else []) or \
            ([(estrutura, (en, "PO", None, False, next((R.al[s] for s in R.adj.get(en, ()) if R.al[s] == al), next((R.al[s] for s in R.adj.get(en, ())), al))))] if en is not None else [])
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
            if not out: return (self.perto(self.abaixo(self.saidas(n0, b0, a0)), met), "do ativo até completar os km", km, k0, None, ["o ativo final está em outra rede"]) if met else ([], "sem localização", km, k0, fim, ["ativos em redes separadas"])
            como = "do ativo inicial ao final"
            if met and sum(R.m[s] for s in out) < .67 * met:       # "toda a rede": completa só com o que fica entre o inicial e o final
                base = self.abaixo(self.saidas(n0, b0, a0))
                for k, a in ini[1:]: base -= self.abaixo(self.saidas(a[0], a[2], a[4]))
                ex = self.perto(self.trifasicos(n0, base) if tri else base, met, out); out |= set(ex); como += ", com os ramais do meio" if ex else ""
            return sorted(out), como, km, k0, fim, av
        if met: return self.perto(self.abaixo(self.saidas(n0, b0, a0)), met), "do ativo até completar os km", km, k0, None, av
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
    F = X["faixa"]; d = d[d.DESCESQUEMA.isin(F["esquemas"])]; L = []; obra = {}
    for r in d.itertuples():
        u = re.sub(r"\s+", " ", G.sem_acento(r.DESCRICAO_OS)); insp = u.startswith("VEGETACAO >") or "> LIMPEZA DE FAIXA >" in u; ex = r.SITUACAO == "EXECUTADA"
        if insp and ex and not str(r.NUM_OBRA or "").strip("0. "): continue
        dia = data_do_servico(r.INICIO_EXEC, r.FIM_EXEC, r.DATA_CRIACAO, F["fechamento_em_lote_dias"]) if ex else None
        if ex and (not dia or dia.year < F["desde"]): continue
        eq = r.num.split(" ")[0]; parcial = bool(RE_PARCIAL.search(u)); mae = RE_MAE.search(u[10:]) if parcial else None
        L.append(dict(os=r.num, eq=eq, al=r.ALIMENTADOR or "", dia=dia, criada=r.DATA_CRIACAO.date() if r.DATA_CRIACAO == r.DATA_CRIACAO else None, sit="feita" if ex and eq in F["equipes"] else "outra equipe" if ex else "pendente" if "REPROGRAM" in r.SITUACAO else "criada",
                      parcial=parcial, mae=f"{mae[1]} {mae[2]}" if mae else None, u=u, el=r.ELEMENTO or "", es=r.ESTRUTURA or "", ponto=insp))
    for o in L:
        if o["parcial"] and o["mae"]: o["vaos"], o["como"], o["km"], o["ini"], o["fim"], o["av"] = [], "dentro da OS " + o["mae"], None, None, None, []
        else: o["vaos"], o["como"], o["km"], o["ini"], o["fim"], o["av"] = A.acha(o["al"], o["u"], o["el"], o["es"], o["ponto"])
        k = collections.Counter()
        for s in o["vaos"]: k[R.classe[s]] += R.m[s]
        o["m"] = {c: round(v) for c, v in k.items()}; o["km_rede"] = round(sum(k.values()) / 1000, 2)
        if o["km"] and o["vaos"] and not .5 <= o["km_rede"] / o["km"] <= 2: o["av"].append(("Revisar: a OS diz %s km e a rede deu %s" % (o["km"], o["km_rede"])).replace(".", ","))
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
        sit = ("no prazo" if not lim or not dia or dia <= lim else "fora do prazo") if ex else "vencida" if lim and lim < base else "a fazer"; p = (r.ALIMENTADOR or "", r.ELEMENTO or "", r.ESTRUTURA or ""); v = A.acha(p[0], "", p[1], p[2], True)[0]; no = no_do(R, A, p, v) if v else None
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
    t = d.DESCESQUEMA.fillna(""); q = d[(d.SITUACAO == "EXECUTADA") & (t.str.match(r"^M[CP] - ") | t.str.upper().str.startswith("DMSL - ") & ~t.str.upper().str.contains("COMISSIONAMENTO")) & ~t.isin(X["faixa"]["esquemas"])]; L, vis, onde = [], set(), {}
    for r in q.itertuples():
        dia = r.FIM_EXEC if r.FIM_EXEC == r.FIM_EXEC else r.INICIO_EXEC
        if dia != dia or dia.year < 2022: continue
        if r.num in ja: continue
        desc = r.DESCRICAO_OS or ""; k = (r.DESCESQUEMA, r.ESTRUTURA or r.ELEMENTO, dia.date(), desc)
        if desc and k in vis: continue
        vis.add(k); p = (r.ALIMENTADOR or "", r.ELEMENTO or "", r.ESTRUTURA or "")
        if p not in onde: v = A.acha(p[0], "", p[1], p[2], True)[0]; no = no_do(R, A, p, v) if v else None; onde[p] = (vao_do(R, A, p[0], no, p[1]), no) if v else None
        o = onde[p]; L.append((r.num, r.DESCESQUEMA.strip(), departamento(r.EQUIPE_EXECUTORA, r.DESCESQUEMA, r.num.split(" ")[0], desc), dia.date(), p[0], o[0] if o else None, o[1] if o else None, p[1]))
    return L


def vao_do(R, A, al, no, el):
    """Vão que responde por um serviço ou ocorrência num ponto. Uma regra só para NAE, manutenção e OS gerada (João, 17/12: o ativo segue a classe que ele abre):
    no poste do religador ou do fusível vale o trecho que ele abre; no resto, o vão que alimenta o ponto."""
    nome = A.nome.get(sem0(el)) if el else None; s = A.abre.get(nome); lado = lambda n: R.postes_no.get(n) or set()
    if s is not None and (R.chave[nome]["no"] == no or lado(R.chave[nome]["no"]) & lado(no)): return s
    return min(R.adj.get(no, ()), key=lambda s: (R.al[s] != al, R.up[s] == no, s), default=None)


def no_do(R, A, p, v):
    """Ponto exato do serviço: o nó do ativo ou do poste da OS; senão, a ponta do vão."""
    n = A.id.get(p[2][4:]) if p[2].startswith("190-") else None
    if n is None and p[2].startswith("190-"): n = next(iter(sorted(A.no_poste.get(p[2][4:], ()))), None)
    if n is None: a = A.ativo(sem0(p[1]), p[0]) if p[1] else None; n = a[0] if a else None
    return n if n is not None and n in R.xy else R.n1[v[0]]
