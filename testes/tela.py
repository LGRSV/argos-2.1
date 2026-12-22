"""Abre o site montado, no computador e no celular, e barra a publicação se a tela ficar preta, der erro ou alguma camada quebrar. Uso: tela.py pasta_do_site
Precisa do Playwright e do Chrome. Sem eles, avisa e deixa passar."""
import http.server, os, re, sys, threading, time
sys.stdout.reconfigure(encoding="utf-8"); PASTA = os.path.abspath(sys.argv[1]); IGNORA = re.compile(r"GPU stall|arcgisonline|fonts\.g|ERR_|favicon|WebGL|Failed to load resource", re.I)


class Srv(http.server.SimpleHTTPRequestHandler):
    """Servidor local com leitura em pedaços, como o GitHub."""
    def __init__(self, *a, **k): super().__init__(*a, directory=PASTA, **k)
    def log_message(self, *a): pass
    def do_GET(self):
        m = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", "")); f = self.translate_path(self.path)
        if not m or not os.path.isfile(f): return super().do_GET()
        n = os.path.getsize(f); a = int(m[1]); b = min(int(m[2] or n - 1), n - 1); self.send_response(206); self.send_header("Content-Range", f"bytes {a}-{b}/{n}"); self.send_header("Content-Length", str(b - a + 1)); self.send_header("Content-Type", "application/octet-stream"); self.end_headers()
        with open(f, "rb") as h: h.seek(a); self.wfile.write(h.read(b - a + 1))


def preta(g):
    """Desvio de cor do meio da tela: mapa desenhado varia muito, tela preta ou travada não."""
    import io
    from PIL import Image, ImageStat
    im = Image.open(io.BytesIO(g.screenshot())).convert("L"); w, h = im.size; return ImageStat.Stat(im.crop((w // 4, h // 4, 3 * w // 4, 3 * h // 4))).stddev[0]


def roda(p, url, w, h, cel):
    b = p.chromium.launch(channel="chrome", headless=True, args=["--enable-gpu", "--use-angle=d3d11", "--ignore-gpu-blocklist"]); c = b.new_context(viewport={"width": w, "height": h}, **(dict(has_touch=True, is_mobile=True, device_scale_factor=2) if cel else {})); g = c.new_page(); er, ruim = [], []; J, esp = g.evaluate, g.wait_for_timeout
    g.on("pageerror", lambda e: er.append(str(e)[:200])); g.on("console", lambda m: er.append(m.text[:200]) if m.type == "error" and not IGNORA.search(m.text) else None)
    def ve(nome, js, t=15000):
        try: g.wait_for_function(js, timeout=t)
        except Exception: ruim.append(nome)
        if er: ruim.append(nome + ": " + er[0]); er.clear()
    t0 = time.time(); g.goto(url); ve("abrir", "window.pronto", 45000); abriu = time.time() - t0
    if ruim: b.close(); return ruim, abriu
    esp(1500)
    if (d := preta(g)) < 8: ruim.append("tela preta (variação %.1f)" % d)
    for k in J("[...document.querySelectorAll('#camadas button')].map(b => b.dataset.k)"):
        J("k => document.querySelector(`#camadas [data-k=${k}]`).click()", k); ve("camada " + k, "k => document.querySelector('#legenda').innerText.length > 20 || innerWidth < 901".replace("k => ", ""), 20000); esp(500); J("k => { const b = document.querySelector(`#camadas [data-k=${k}]`); if (b.getAttribute('aria-pressed') === 'true') b.click(); }", k)
    for r in ("to:", "polo:Araguaína", "mun:Goiatins"): g.select_option("#regiao", r); ve("região " + r, "document.querySelector('#painel').innerText.includes('NAE em')", 25000)
    J("location.hash = '#al=LD03010004&t=T1'"); ve("abrir trecho", "window.E.trecho && document.querySelector('#painel').innerHTML.includes('Começa em')", 25000); g.keyboard.press("Control+m"); ve("Ctrl+M", "window.ES.X.R && window.ES.X.R.tamanho(window.ES.X.rec) > 1e5 && !document.querySelector('#exl').hidden", 25000); g.keyboard.press("Control+m"); esp(400)
    J("window.GVabre ? window.GVabre() : document.querySelector('#gvb').click()"); ve("tabela", "document.querySelectorAll('#gc .gl').length > 3", 45000); J("document.querySelector('#gx').click()"); J("BU.procura('7901105009')"); ve("busca", "BU.estado().bres.some(r => r.n === '7901105009')"); b.close(); return ruim, abriu


if __name__ == "__main__":
    try: from playwright.sync_api import sync_playwright
    except ImportError: print("sem Playwright neste PC: a tela não foi testada"); sys.exit(0)
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Srv); threading.Thread(target=s.serve_forever, daemon=True).start(); url = "http://127.0.0.1:%d/" % s.server_port; t = time.time(); R = []
    with sync_playwright() as p:
        for nome, w, h, cel in (("computador", 1366, 768, False), ("celular", 390, 844, True)): r, a = roda(p, url, w, h, cel); R += [nome + ", " + x for x in r]; print("%s: abriu em %.1f s, %s" % (nome, a, "tudo certo" if not r else "; ".join(r)))
    print("teste de tela: %d problemas em %.0f s" % (len(R), time.time() - t)); sys.exit(1 if R else 0)
