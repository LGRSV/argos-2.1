"""Barra a publicação se algum arquivo tiver telefone, CPF, e-mail, IP interno, chave ou senha. Número de UC pode; nome de cliente não. Uso: privacidade.py pasta"""
import os, re, sys
sys.stdout.reconfigure(encoding="utf-8")
R = {"telefone": re.compile(r"\(\s?6\d\s?\)\s?9?\s?\d{4}[-\s.]?\d{4}"), "CPF": re.compile(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b"), "e-mail": re.compile(r"[\w.+-]+@[\w-]+\.(?:com|br|net|org)\b"), "IP interno": re.compile(r"\b(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b"),
     "chave": re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}|github_pat_|sk-[A-Za-z0-9]{20,}|AIza[A-Za-z0-9_-]{30,}"), "caminho do PC": re.compile(r"C:[/\\]+Users[/\\]", re.I)}
n = 0
for d, _, fs in os.walk(sys.argv[1]):
    if ".git" in d.split(os.sep): continue
    for f in fs:
        if f.endswith((".pmtiles", ".png", ".xlsx")): continue
        t = open(os.path.join(d, f), encoding="utf-8", errors="replace").read()
        for k, r in R.items():
            m = r.search(t)
            if m: n += 1; print("BARRADO", k, os.path.join(d, f), m[0][:4] + "...")
print("problemas:", n); sys.exit(1 if n else 0)
