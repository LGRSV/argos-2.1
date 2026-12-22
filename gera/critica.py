"""Passo 5 - NAE: vem só da Crítica. Cada ocorrência de vegetação vai para o ativo que atuou e para o trecho certo.
As regras para leigo estão em fluxograma/regras.js (cri, nae)."""
import collections, csv, datetime as dt, glob, os, re
import gis as G

VEG = re.compile(r"(ARVORE|EUCALIPTO)"); num = lambda s: float("0" + s.strip().replace(",", ".")) if s.strip() else 0.0


def le(pasta, ano):
    """{ocorrência: passos}. Passo repetido em dois arquivos conta uma vez, pelo arquivo do mês da competência."""
    oc, ate = collections.OrderedDict(), None
    for f in sorted(glob.glob(os.path.join(pasta, "Critica-CHEIO_*-%d.txt" % ano))):
        if getattr(os.stat(f), "st_file_attributes", 0) & 0x401000: raise OSError("arquivo só na nuvem, não baixei: " + os.path.basename(f))      # OneDrive: só lê o que já está neste PC
        with open(f, encoding="cp1252", errors="replace", newline="") as h:
            r = csv.reader(h, delimiter=";", quoting=csv.QUOTE_NONE); I = {c.strip(): i for i, c in enumerate(next(r))}; g = lambda x, c: x[I[c]].strip()
            for x in r:
                if len(x) < 60: continue
                try: ini = dt.datetime.strptime(g(x, "DTA_ABERT"), "%d/%m/%Y %H:%M")
                except ValueError: continue
                ate = max(ate or ini, ini); causa, sub = G.sem_acento(g(x, "DES_CAUSA_INTER_CAU")), G.sem_acento(g(x, "DES_SUB_CAUSA_INTER_SCR")); mes = g(x, "DTA_CMPT_HDE")
                if "MEIO AMBIENTE" not in causa or not VEG.match(sub): continue
                k = g(x, "NUM_SEQ_OPER_INIC_HDE"); p = (g(x, "NUM_PASSO_INIC_HDE"), g(x, "NUM_PASSO_FIM_HDE"), g(x, "COD_ELE_INTERROMPIDO"), g(x, "COD_ALIMENTADOR"), g(x, "COD_CONJUNTO"), g(x, "LOCALIDADE"), g(x, "DTA_ABERT")); o = oc.setdefault(k, dict(passos={}, mes="20" + mes[6:8] + mes[3:5], sub=sub.capitalize(), al=g(x, "COD_ALIMENTADOR"), bt="BT" in g(x, "DES_ORIG_ORI"), col=g(x, "TIPO_INTER_KTI") == "COLETIVO"))
                o["passos"].setdefault(p, dict(ini=ini, tipo=g(x, "COD_ELE_REDE_PROBLEMA"), prob=g(x, "COD_ELE_PROBLEMA"), abriu=g(x, "COD_ELE_INTERROMPIDO"), abr=g(x, "ABRANGÊNCIA") if "ABRANGÊNCIA" in I else x[9].strip(), cons=num(g(x, "QTD_CONS_INTER_FAT")), dur=num(g(x, "DURACAO")), dec=num(g(x, "QTD_IDEC_CONJ")), fec=num(g(x, "QTD_IFEC_CONJ"))))
    return oc, ate


def liga(R, A, oc):
    """Ativo do defeito; sem ele, o que abriu primeiro. Disjuntor conta no T1; religador e fusível no trecho que abrem; trafo e outros no trecho onde estão."""
    abre = {}
    for s in R.ordem:
        if R.disp[s] and R.disp[s] not in abre: abre[R.disp[s]] = s
    t1 = {x["al"]: t for t, x in enumerate(R.trechos) if x["classe"] == 1}; L, vis = [], set(); from_ = __import__("os_rede").sem0
    for k, o in oc.items():
        P = sorted(o["passos"].values(), key=lambda p: p["ini"]); p0 = P[0]; al = o["al"]; onde, no, at = None, None, None
        for cod in dict.fromkeys([p["prob"] for p in P] + [p["abriu"] for p in P]):
            if not cod: continue
            if p0["abr"].startswith("DJ") or re.fullmatch(r"\d{3}R\d{3}", cod) and from_(cod) not in A.num or cod.startswith("DJ"): onde, at = ("T1", cod) if al in t1 else (None, cod); break
            a = A.ativo(from_(cod), al)
            if a:
                no, at = a[0], cod; nome = next((c[4] for c in A.num[from_(cod)]), cod); s = abre.get(nome)
                if s is None: ss = sorted(R.adj.get(no, ()), key=lambda s: (R.al[s] != al, R.up[s] == no)); s = ss[0] if ss else None
                onde = s; break
        t = t1.get(al) if onde == "T1" else R.trecho[onde] if onde is not None else None; ev = (at, p0["ini"], t)
        if at and ev in vis: continue                              # o mesmo evento lançado em dois alimentadores conta 1
        vis.add(ev); se = p0["tipo"] == "SE"
        if onde == "T1": no = R.fonte[al][0]
        L.append(dict(id=k, mes=o["mes"], ini=p0["ini"], al=al, trecho=None if se else t, ativo=at or p0["prob"], tipo=p0["abr"], no=no if not se else None, bt=o["bt"], col=o["col"], sub=o["sub"], cons=round(max(p["cons"] for p in P)), chi=round(sum(p["cons"] * p["dur"] / 60 for p in P), 1), dec=round(sum(p["dec"] for p in P), 5), fec=round(sum(p["fec"] for p in P), 5), dur=round(max(p["dur"] for p in P)), se=se))
    return L
