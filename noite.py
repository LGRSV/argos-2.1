"""Rotina da noite: se chegou base nova, refaz os dados, passa em todas as travas e publica. Se algo travar, o site fica como está e o dono recebe um aviso.
Uso: noite.py          roda agora
     noite.py --ver    só diz que bases mudaram desde a última publicação"""
import glob, json, os, subprocess, sys, urllib.request
AQ = os.path.dirname(os.path.abspath(__file__)); L = json.load(open(os.path.join(AQ, "local.json"), encoding="utf-8")); MARCA = os.path.join(L["trabalho"], "noite.json")
BASES = {"gis": "*.gpkg", "os_status": "OS_STATUS_*.parquet", "critica": "*.txt", "tmae": "TMAE_*.txt", "incendio": "redes/incendios.json"}


def olha():
    return {k + "/" + os.path.basename(f): [os.path.getsize(f), int(os.path.getmtime(f))] for k, m in BASES.items() for f in glob.glob(os.path.join(L[k], m))}


def avisa(t):
    if not L.get("avisa"): return print(t)
    q = urllib.request.Request("http://localhost:8081/api/send", json.dumps({"recipient": L["avisa"], "message": t}).encode(), {"Content-Type": "application/json"}); urllib.request.urlopen(q, timeout=60).read()


def main():
    hoje = olha(); velho = json.load(open(MARCA, encoding="utf-8")) if os.path.exists(MARCA) else {}; mudou = sorted(k for k in hoje if hoje[k] != velho.get(k)); print("mudou:", ", ".join(mudou) or "nada")
    if "--ver" in sys.argv or not mudou: return
    for nome, cmd in (("refazer os dados", ["gera/tudo.py"]), ("publicar", ["publica.py", "Dados novos: " + ", ".join(sorted({k.split("/")[0] for k in mudou}))])):
        r = subprocess.run([sys.executable, "-X", "utf8", *cmd], cwd=AQ, capture_output=True, text=True, encoding="utf-8", errors="replace"); print(r.stdout[-4000:], r.stderr[-2000:])
        if r.returncode: avisa(f"ARGOS 2.1: não consegui {nome} esta noite, e o site ficou como estava. Motivo: " + (r.stderr.strip() or r.stdout.strip()).splitlines()[-1][:300]); sys.exit(1)
    with open(MARCA, "w", encoding="utf-8") as f: json.dump(hoje, f)


if __name__ == "__main__": sys.stdout.reconfigure(encoding="utf-8"); main()
