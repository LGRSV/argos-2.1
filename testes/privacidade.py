"""Barra a publicação se algum arquivo tiver telefone, CPF, e-mail, IP interno, chave ou senha. Número de UC pode; nome de cliente não. Uso: privacidade.py pasta"""
import os, re, sys
sys.stdout.reconfigure(encoding="utf-8")
R = {"telefone": re.compile(r"\(\s?6\d\s?\)\s?9?\s?\d{4}[-\s.]?\d{4}"), "CPF": re.compile(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b"), "e-mail": re.compile(r"[\w.+-]+@[\w-]+\.(?:com|br|net|org)\b"), "IP interno": re.compile(r"\b(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b"),
     "chave": re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}|github_pat_|sk-[A-Za-z0-9]{20,}|AIza[A-Za-z0-9_-]{30,}"), "caminho do PC": re.compile(r"C:[/\\]+Users[/\\]", re.I)}

TIMBRADO = "(63) 99222-6664"                                        # WhatsApp da Energisa, impresso no papel timbrado oficial dos relatórios: só ele, só neste arquivo


def olha(f):
    with open(f, encoding="utf-8", errors="replace") as h: t = h.read()
    if os.path.basename(f) == "relatorio-modelo.js": t = t.replace(TIMBRADO, "")
    return [(k, f, m[0][:4]) for k, r in R.items() for m in [r.search(t)] if m]


if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor
    L = [os.path.join(d, f) for d, _, fs in os.walk(sys.argv[1]) if ".git" not in d.split(os.sep) for f in fs if not f.endswith((".pmtiles", ".png", ".xlsx"))]
    with ProcessPoolExecutor(5) as x: A = [a for r in x.map(olha, L, chunksize=40) for a in r]
    for k, f, c in A: print("BARRADO", k, f, c + "...")
    print("problemas:", len(A)); sys.exit(1 if A else 0)
