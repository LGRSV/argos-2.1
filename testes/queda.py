"""Barra a publicação se algum dado encolheu mais de 3% em relação ao que está no ar, se um alimentador sumiu ou perdeu mais de 20% da rede,
ou se os km de uma classe mudaram mais de 5% no estado. Uso: queda.py <no ar> <novo>"""
import collections, json, os, sys


def conta(d):
    q = collections.Counter()
    for p, ks in (("al", ("tr", "os")), ("sv", ("ins", "ger", "man", "nae")), ("at", None), ("net", ("p",))):
        for f in os.listdir(f"{d}/{p}") if os.path.isdir(f"{d}/{p}") else ():
            with open(f"{d}/{p}/{f}", encoding="utf-8") as h: j = json.load(h)
            q[p + " alimentadores"] += 1
            if ks is None: q["ativos"] += len(j); continue
            for k in ks:
                q[f"{p} {k}"] += len(j[k])
                if k == "nae":
                    for r in j[k]: q["nae %d" % (r[1] // 10 ** 8)] += 1
    r = json.load(open(d + "/resumo.json", encoding="utf-8")); q["km"] = sum(r["km"]) // 1000; return q, {a[0]: sum(a[5]) / 1000 for a in r["als"]}, [k / 1000 for k in r["km"]]


if __name__ == "__main__":
    (a, ka, ca), (b, kb, cb) = conta(sys.argv[1]), conta(sys.argv[2]); ruim = [f"{k}: {a[k]} -> {b[k]}" for k in sorted(a) if b[k] < a[k] * .97]
    ruim += [f"{k}: sumiu" if k not in kb else f"{k}: {ka[k]:.1f} -> {kb[k]:.1f} km" for k in sorted(ka) if ka[k] > .5 and kb.get(k, 0) < ka[k] * .8]; ruim += [f"T{i + 1}: {x:.0f} -> {y:.0f} km" for i, (x, y) in enumerate(zip(ca, cb)) if abs(y - x) > .05 * x]
    mudou = [(k, kb[k] - ka[k]) for k in ka if k in kb and abs(kb[k] - ka[k]) > max(.5, .01 * ka[k])]; print("km no estado: " + ", ".join(f"T{i + 1} {x:.0f} -> {y:.0f}" for i, (x, y) in enumerate(zip(ca, cb))) + f"; {len(mudou)} alimentadores mudaram mais de 1%: " + ", ".join(f"{k} {v:+.1f}" for k, v in sorted(mudou, key=lambda x: -abs(x[1]))[:12]))
    print("queda:", ruim or "nenhuma"); sys.exit(1 if ruim else 0)
