"""Passo 9 - Prioridade da limpeza: os valores crus da nota de cada trecho. O peso, os cortes P1 a P4 e a ordem ficam na tela
(site/prioridade.js), porque quem usa pode mudar. NAE, DEC e FEC saem dos arquivos da tela (al/ e sv/), sem conta própria.
Regras do dono (planilha de 03/12/2026):
- conta 12 meses de NAE, ou só o que veio depois da última limpeza que, somada às mais novas, cobriu metade do trecho;
- T1 com 500 m ou mais e sem limpeza assim há 3 anos vai para o topo;
- limpo há pouco (80% do trecho em 6, 9 ou 12 meses) sai da fila, a não ser que tenha dado NAE depois; com OS aberta em 30% dele, também;
- T1 com NAE em 3 meses diferentes, ou 2 em 90 dias, é no mínimo P1; qualquer trecho com NAE em 4 meses é no mínimo P2."""
import collections, datetime as dt, json, os, re, sys
import gis as G

METADE, QUASE, ABERTA, CARENCIA, ANOS_T1, MIN_T1 = .5, .8, .3, {1: 183, 2: 274, 3: 365}, 3, 500
num = lambda d: d.year * 10000 + d.month * 100 + d.day; dia = lambda n: dt.date(n // 10000, n // 100 % 100, n % 100); sem0 = lambda s: str(s or "").strip().lstrip("0")
BASE = os.path.join(G.RAIZ, "base", "lentes.json")


def lentes():
    """Notas de imagem e de meio ambiente (1 a 4) da planilha do dono: por ativo e, sem ele, a maior do alimentador. Só relê a planilha se ela estiver neste PC e for mais nova."""
    velho = json.load(open(BASE, encoding="utf-8")) if os.path.exists(BASE) else None
    try: arq = G.local("lentes"); st = os.stat(arq)
    except (KeyError, OSError): return velho
    if velho and velho["de"] >= int(st.st_mtime) or getattr(st, "st_file_attributes", 0) & 0x401000: return velho      # só na nuvem: não baixa
    import openpyxl
    at, al, plano = {}, {}, lambda s: re.sub(r"[^a-z0-9]+", " ", G.sem_acento(str(s or "")).lower()).strip()
    for ws in openpyxl.load_workbook(arq, read_only=True, data_only=True):
        I = None
        for i, r in enumerate(ws.iter_rows(values_only=True)):
            if I is None:
                n = [plano(x) for x in r]; q = lambda *p: next((j for j, x in enumerate(n) if any(x.startswith(k) for k in p)), None); img, ma = q("lente de im"), q("lente de ma", "lente de meio")
                if img is not None and ma is not None: I = dict(img=img, ma=ma, ini=next((j for j, x in enumerate(n) if x == "ativo inicial"), None), chave=next((j for j, x in enumerate(n) if x == "chave"), None), al=next((j for j, x in enumerate(n) if x in ("alimentador", "codigo do alimentador")), None), data=next((j for j, x in enumerate(n) if x in ("data", "datacriacao", "data criacao", "criado", "data de criacao")), None))
                elif i > 9: break
                continue
            g = lambda k: r[I[k]] if I[k] is not None and I[k] < len(r) else None; d = g("data"); m = re.search(r"(20\d\d)", str(d)) if not isinstance(d, (dt.datetime, dt.date)) else None; ano = d.year if isinstance(d, (dt.datetime, dt.date)) else int(m[1]) if m else 0
            if ano not in (2025, 2026): continue
            nota = lambda v: int(round(float(str(v).replace(",", ".")))) if re.fullmatch(r"\s*\d+([.,]\d+)?\s*", str(v)) and 0 < float(str(v).replace(",", ".")) <= 10 else 0; v = [nota(g("img")), nota(g("ma"))]
            if not any(v): continue
            for k in ("ini", "chave"):
                c = sem0(re.sub(r"\.0$", "", str(g(k) or "")))
                if c and (c not in at or str(d) >= at[c][0]): at[c] = (str(d), v)
            a = str(g("al") or "").strip().upper()
            if re.fullmatch(r"[A-Z]{2}\d{8}", a): al[a] = [max(p) for p in zip(al.get(a, [0, 0]), v)]
        if I: break
    if not al: return velho
    o = dict(de=int(st.st_mtime), at={k: v for k, (_, v) in sorted(at.items())}, al=dict(sorted(al.items())), img=(velho or {}).get("img", {}))
    with open(BASE, "w", encoding="utf-8", newline="\n") as f: json.dump(o, f, ensure_ascii=False, separators=(",", ":"))
    return o


def corte(fx, m, parte):
    """Dia mais recente em que o que foi limpo dali em diante, somado, cobre a parte pedida do trecho. Cada vão conta uma vez, na última limpeza dele."""
    s = 0
    for k in sorted((int(k) for k in fx if int(k)), reverse=True):
        s += fx[str(k)]
        if s >= parte * m - .5: return k
    return 0


def abertas(R, FX):
    """{trecho: (metros com OS de faixa ainda não feita, a OS que mais cobre)}"""
    v, q = collections.defaultdict(set), collections.defaultdict(collections.Counter)
    for o in FX:
        if o["sit"] == "feita": continue
        for s in o["vaos"]: v[R.trecho[s]].add(s); q[R.trecho[s]][o["os"]] += R.m[s]
    return {t + 1: (sum(R.m[s] for s in x), q[t].most_common(1)[0][0]) for t, x in v.items()}


def tudo(pasta, AB):
    J = lambda f: json.load(open(os.path.join(pasta, f), encoding="utf-8")); res = J("resumo.json"); ate = dt.date.fromisoformat(res["bases"]["critica"]); de, n90, t1 = num(ate - dt.timedelta(365)), num(ate - dt.timedelta(90)), num(ate.replace(year=ate.year - ANOS_T1) if (ate.month, ate.day) != (2, 29) else ate.replace(year=ate.year - ANOS_T1, day=28)); L = lentes() or dict(at={}, al={}, img={}); o, n = {}, collections.Counter()
    for a in res["als"]:
        al = a[0]; d = J("al/%s.json" % al); arq = os.path.join(pasta, "sv", al + ".json"); s = J("sv/%s.json" % al) if os.path.exists(arq) else dict(pt=[], nae=[]); oc = collections.defaultdict(list); P = []
        for r in s["nae"]:
            t, q = s["pt"][r[9]][4], r[1] // 10000
            if t and q > de: oc[t].append((q, r[6], r[7]))
        for t in d["tr"]:
            i, nome, c, ini, m = t[0], t[1], t[2], t[3], t[6]; E = oc.get(i, ())
            if c > 1 and not E: continue
            c50, c80 = corte(t[9], m, METADE), corte(t[9], m, QUASE); desde = c50 if c50 > de else 0; V = [e for e in E if e[0] > desde]
            meses, p90 = len({e[0] // 100 for e in E}), sum(e[0] > n90 for e in E); topo = c == 1 and m >= MIN_T1 and c50 < t1
            pouco = c80 and (ate - dia(c80)).days <= CARENCIA[c]; volta = pouco and any(e[0] >= c80 for e in E); ab, os_ = AB.get(i, (0, "")); fila = 2 if pouco and not volta else 1 if ab >= ABERTA * m else 0
            piso = 1 if topo or c == 1 and (meses >= 3 or p90 >= 2) else 2 if meses >= 4 else 4; k = sem0(al if c == 1 else ini); nota = L["at"].get(k) or L["al"].get(al) or [L.get("img", {}).get(al, 0), 0]
            P.append([i, nome, c, ini, m, *t[11], (t[8] or [""])[0], len(V), round(sum(e[1] for e in V), 5), round(sum(e[2] for e in V), 5), *nota, desde, c50, len(E), meses, p90, piso, int(topo), fila, os_ if fila == 1 else "", int(bool(volta)), 1 if k in L["at"] else 2 if any(nota) else 0, t[13][1]]); n["trechos"] += 1; n["fila%d" % fila] += 1; n["topo"] += topo
        if P: o[al] = P
    with open(os.path.join(pasta, "prioridade.json"), "w", encoding="utf-8") as f: json.dump(dict(de=de, ate=num(ate), al=o), f, ensure_ascii=False, separators=(",", ":"))
    return dict(n, KB=round(os.path.getsize(os.path.join(pasta, "prioridade.json")) / 1000))


if __name__ == "__main__": L = lentes(); print("ativos com nota", len(L["at"]), "alimentadores", len(L["al"]))
