"""Publica o site: confere privacidade, copia tela e dados para o ramo gh-pages e envia. Uso: publica.py "o que mudou"
O ramo do site guarda só a última versão (sem histórico), para o repositório não crescer todo dia."""
import json, os, re, shutil, subprocess, sys, time
AQ = os.path.dirname(os.path.abspath(__file__)); L = json.load(open(os.path.join(AQ, "local.json"), encoding="utf-8")); S = L["site"]; v = time.strftime("%m%d%H%M")
for d in ((sys.argv[2] if len(sys.argv) > 2 else os.path.join(AQ, "site")), L["dados"]):
    if subprocess.run([sys.executable, os.path.join(AQ, "testes", "privacidade.py"), d]).returncode: sys.exit("não publiquei: tem dado sensível")
if os.path.isdir(os.path.join(S, "dados", "al")) and "--encolheu-mesmo" not in sys.argv and subprocess.run([sys.executable, os.path.join(AQ, "testes", "queda.py"), os.path.join(S, "dados"), L["dados"]]).returncode: sys.exit("não publiquei: algum dado encolheu")
shutil.copytree((sys.argv[2] if len(sys.argv) > 2 else os.path.join(AQ, "site")), S, dirs_exist_ok=True); shutil.rmtree(os.path.join(S, "dados"), ignore_errors=True); shutil.copytree(L["dados"], os.path.join(S, "dados"))
with open(os.path.join(S, "dados", "versao.json"), "w") as f: json.dump({"v": v}, f)
p = os.path.join(S, "index.html"); h = open(p, encoding="utf-8").read(); h = re.sub(r'(argos\.css|app\.js)(\?v=\d+)?"', r'\1?v=%s"' % v, h); open(p, "w", encoding="utf-8", newline="\n").write(h)
for f in os.listdir(S):                                          # toda importação leva a versão: o navegador nunca mistura arquivo velho com novo
    if f.endswith(".js"): q = os.path.join(S, f); t = open(q, encoding="utf-8").read(); open(q, "w", encoding="utf-8", newline="\n").write(re.sub(r"""(['"])\./([\w-]+\.js)(?:\?v=\d+)?\1""", lambda m: f"{m[1]}./{m[2]}?v={v}{m[1]}", t))
g = lambda *a: subprocess.run(["git", "-C", S, *a], check=True, capture_output=True, text=True).stdout.strip()
msg = sys.argv[1] + "\n\nCo-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>\nClaude-Session: https://claude.ai/code/session_01786Bh3Yp2kMyY6oRQ79624"
g("add", "-A"); arv = g("write-tree"); c = subprocess.run(["git", "-C", S, "commit-tree", arv, "-m", msg], check=True, capture_output=True, text=True).stdout.strip(); velho = g("rev-parse", "origin/gh-pages")
g("update-ref", "refs/heads/gh-pages", c); print(subprocess.run(["git", "-C", S, "push", "--force-with-lease=gh-pages:" + velho, "origin", "gh-pages"], capture_output=True, text=True).stderr.strip()[-200:]); print("versão", v)
