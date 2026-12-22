"""Barra a publicação se algum dado encolheu mais de 3% em relação ao que está no ar. Uso: queda.py <no ar> <novo>"""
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
    r = json.load(open(d + "/resumo.json", encoding="utf-8")); q["km"] = sum(r["km"]) // 1000; return q


if __name__ == "__main__":
    a, b = conta(sys.argv[1]), conta(sys.argv[2]); ruim = [f"{k}: {a[k]} -> {b[k]}" for k in sorted(a) if b[k] < a[k] * .97]
    print("queda:", ruim or "nenhuma"); sys.exit(1 if ruim else 0)
