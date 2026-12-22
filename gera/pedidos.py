"""Passo 7f - Solicitações de limpeza de faixa feitas no aplicativo (pedidos.json). O caminho de cada pedido sai do mesmo achador das OS: do ativo inicial ao final, pela rede.
O texto livre do pedido não é publicado, porque às vezes cita cliente. Linha: [número, data, prioridade, km do pedido, km na rede, departamento, OS, procedente, alimentador, polo do trecho,
ativo inicial, ativo final, lat, lon, trechos, classe (a do ativo inicial; sem ele, a do final), aviso]"""
import collections, json, os, re
import gis as G, paineis as PA

PRI = {"Emergencial": "E", "Alta": "A", "Programável": "P", "Baixa": "B"}


def le(R, A):
    """Pedidos com os vãos de cada um. O alimentador vale o do ativo inicial."""
    try: arq = G.local("pedidos")
    except KeyError: return [], 0
    if not os.path.exists(arq): return [], 0
    with open(arq, encoding="utf-8") as f: J = json.load(f)
    L, als = [], set(R.al)
    for x in J["s"]:
        limpo = lambda t: [q for q in re.findall(r"\d{8,11}|\d{3}R\d{3}", str(t or "").upper())]; i, f = limpo(x["ai"]), limpo(x["af"]); al = str(x["al"]).strip().upper(); km = x["km"] if isinstance(x["km"], (int, float)) and 0 < x["km"] < 500 else 0; v, av = [], ""
        a = next((q for q in (A.ativo(A.sem0(k), al) for k in i + f) if q), None); al = a[4] if a and a[4] in als else al
        if al in als and i:
            d = ("ENTRE O ATIVO %s ATE %s" % (i[0], " E ".join(f)) if f else "DO ATIVO %s" % i[0]) + (" COM %s KM" % str(km).replace(".", ",") if km else "")
            v, como, _, _, _, avs = A.acha(al, d, i[0], "", False); av = "" if v else (avs or [como])[0]
        elif not i: av = "o pedido não traz o número do ativo inicial"
        else: av = "alimentador fora da rede"
        k = collections.Counter()
        for s in v: k[R.trecho[s]] += R.m[s]
        s0 = None
        for q in i + f:
            a = A.ativo(A.sem0(q), al)
            if a and (s0 := next((s for s in R.adj.get(a[0], ()) if R.al[s] == a[4] and R.up[s] == a[0]), None) or next(iter(R.adj.get(a[0], ())), None)) is not None: no = a[0]; break
        la, lo = G.utm_ll(*R.xy[no]) if s0 is not None else (0, 0)
        L.append(dict(os="APP %d" % x["i"], vaos=v, km=km, km_rede=round(sum(k.values()) / 1000, 2), linha=[x["i"], int(x["d"].replace("-", "")), PRI.get(x["p"], ""), km, round(sum(k.values()) / 1000, 2), x["dep"], re.sub(r"\s+", " ", x["os"]).strip(), int(x.get("ctr") == "SIM"), al, "", ", ".join(i) or str(x["ai"])[:20], ", ".join(f) or str(x["af"])[:20], round(la, 5), round(lo, 5), PA.vale(R, k), R.classe[s0] if s0 is not None else 0, av]))
    return L, max((o["linha"][1] for o in L), default=0)


def tudo(R, L, pasta):
    polo = {a: c["polo"] for a, c in PA.cadastro(R)[0].items()}
    for o in L: o["linha"][9] = polo.get(o["linha"][8], "")
    with open(pasta + "/pedidos.json", "w", encoding="utf-8") as f: json.dump([o["linha"] for o in L], f, ensure_ascii=False, separators=(",", ":"))
    return dict(pedidos=len(L), com_caminho=sum(bool(o["vaos"]) for o in L), com_ponto=sum(bool(o["linha"][12]) for o in L), procedentes=sum(o["linha"][7] for o in L), batem=sum(.67 <= o["km_rede"] / o["km"] <= 1.5 for o in L if o["km"] and o["vaos"]))
