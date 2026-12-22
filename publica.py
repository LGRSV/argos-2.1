"""Publica o site: confere privacidade e tamanho, copia tela e dados para o ramo gh-pages, envia e espera aparecer no endereço oficial.
Uso: publica.py "o que mudou" [pasta da tela] [--encolheu-mesmo]      publica.py --volta      põe de volta no ar a versão anterior, inteira
O ramo do site guarda só a última versão (sem histórico), para o repositório não crescer todo dia. A anterior fica no ramo local "anterior"."""
import json, os, re, shutil, subprocess, sys, time, urllib.request
SITE = "https://lgrsv.github.io/argos-2.1/"
AQ = os.path.dirname(os.path.abspath(__file__)); L = json.load(open(os.path.join(AQ, "local.json"), encoding="utf-8")); S = L["site"]; v = time.strftime("%m%d%H%M")
g = lambda *a: subprocess.run(["git", "-C", S, *a], check=True, capture_output=True, text=True).stdout.strip()


def envia(velho):
    """Só diz que publicou depois que o GitHub aceitou e o endereço oficial mostrou a versão."""
    r = subprocess.run(["git", "-C", S, "push", "--force-with-lease=gh-pages:" + velho, "origin", "gh-pages"], capture_output=True, text=True); print(r.stderr.strip()[-200:])
    if r.returncode: sys.exit("não publiquei: o GitHub recusou o envio (outra sessão pode ter publicado antes)")
    v = json.loads(g("show", "gh-pages:dados/versao.json"))["v"]; print("versão", v, flush=True)
    for i in range(60):
        try:
            if json.load(urllib.request.urlopen(SITE + "dados/versao.json?x=%d" % (time.time() * 1000), timeout=20))["v"] == v: return print("no ar", v)
        except OSError: pass
        time.sleep(10)
    sys.exit("enviado, mas em 10 minutos o site ainda não mostrou a versão " + v)


if "--volta" in sys.argv:
    agora = g("rev-parse", "origin/gh-pages"); antes = g("rev-parse", "anterior"); g("branch", "-f", "anterior", agora); g("update-ref", "refs/heads/gh-pages", antes); g("reset", "--hard", "gh-pages") if g("rev-parse", "--abbrev-ref", "HEAD") == "gh-pages" else None; envia(agora); sys.exit(0)
for d in ((sys.argv[2] if len(sys.argv) > 2 else os.path.join(AQ, "site")), L["dados"]):
    if subprocess.run([sys.executable, os.path.join(AQ, "testes", "privacidade.py"), d]).returncode: sys.exit("não publiquei: tem dado sensível")
if os.path.isdir(os.path.join(S, "dados", "al")) and "--encolheu-mesmo" not in sys.argv and subprocess.run([sys.executable, os.path.join(AQ, "testes", "queda.py"), os.path.join(S, "dados"), L["dados"]]).returncode: sys.exit("não publiquei: algum dado encolheu")
NOVO = sys.argv[2] if len(sys.argv) > 2 else os.path.join(AQ, "site")
for x in os.listdir(S):                                          # página que saiu do projeto não fica solta no site
    if x[0] != "." and x != "dados" and not os.path.exists(os.path.join(NOVO, x)): (shutil.rmtree if os.path.isdir(os.path.join(S, x)) else os.remove)(os.path.join(S, x))
shutil.copytree(NOVO, S, dirs_exist_ok=True); shutil.rmtree(os.path.join(S, "dados"), ignore_errors=True); shutil.copytree(L["dados"], os.path.join(S, "dados"))
with open(os.path.join(S, "dados", "versao.json"), "w") as f: json.dump({"v": v}, f)
p = os.path.join(S, "index.html"); h = open(p, encoding="utf-8").read(); h = re.sub(r'(argos\.css|app\.js)(\?v=\d+)?"', r'\1?v=%s"' % v, h); open(p, "w", encoding="utf-8", newline="\n").write(h)
for f in os.listdir(S):                                          # toda importação leva a versão: o navegador nunca mistura arquivo velho com novo
    if f.endswith(".js"): q = os.path.join(S, f); t = open(q, encoding="utf-8").read(); open(q, "w", encoding="utf-8", newline="\n").write(re.sub(r"""(['"])\./([\w-]+\.js)(?:\?v=\d+)?\1""", lambda m: f"{m[1]}./{m[2]}?v={v}{m[1]}", t))
if subprocess.run([sys.executable, "-X", "utf8", os.path.join(AQ, "testes", "tela.py"), S]).returncode: sys.exit("não publiquei: a tela não passou no teste")
if shutil.which("node") and subprocess.run(["node", "--no-warnings", os.path.join(AQ, "testes", "rede.mjs"), os.path.join(S, "dados")]).returncode: sys.exit("não publiquei: há trecho que trava o Ctrl+M")
tam = sum(os.path.getsize(os.path.join(p, f)) for p, _, fs in os.walk(S) if ".git" not in p.split(os.sep) for f in fs) / 1e6
if tam > 900: sys.exit("não publiquei: o site tem %.0f MB, e o GitHub aceita até 1 GB" % tam)
msg = sys.argv[1] + "\n\nCo-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>\nClaude-Session: https://claude.ai/code/session_01786Bh3Yp2kMyY6oRQ79624"
g("add", "-A"); arv = g("write-tree"); c = subprocess.run(["git", "-C", S, "commit-tree", arv, "-m", msg], check=True, capture_output=True, text=True).stdout.strip(); velho = g("rev-parse", "origin/gh-pages")
g("branch", "-f", "anterior", velho); g("update-ref", "refs/heads/gh-pages", c); envia(velho)
