"""Refaz tudo, das bases até os arquivos da tela, numa pasta nova; só troca a que está valendo se nenhum dado encolheu e os números baterem.
Uso: tudo.py            O GIS só é relido quando a base dele muda. Com --sem-trocar, para na pasta nova. Roda em prioridade baixa para não atrapalhar quem está no PC."""
import collections, datetime as dt, glob, json, os, pickle, re, shutil, sqlite3, struct, subprocess, sys, time
import gis as G, rede as RE, classe as C, trechos as TR, os_rede as O, critica as N, mapa as M, paineis as PA, servicos as SV, net as NE, ativos as AT, indicadores as IN_, busca as BU, tmae as TM, cadastro as CA, prioridade as PR, pedidos as PE

NOME_BT = {"LD03010153": "LD03020023", "AL01090074": "LD04028074"}      # alimentador que na baixa tensão ainda tem o nome antigo


def rede():
    p, b = os.path.join(G.local("trabalho"), "rede.pkl"), os.path.join(G.local("gis"), "rede_gsa_blocos.gpkg")
    if not os.path.exists(p) or os.path.getmtime(b) > os.path.getmtime(p):
        with open(p + ".novo", "wb") as f: pickle.dump(RE.monta().__dict__, f, protocol=5)
        os.replace(p + ".novo", p)
    return C.le_rede(), dt.date.fromtimestamp(os.path.getmtime(b))


def baixa_tensao(R, TF):
    """Km por alimentador (rede e ramal até a casa) e as linhas para o mapa. O alimentador é o do trafo que liga o vão; o escrito na base pode estar velho ou vazio."""
    c = sqlite3.connect("file:%s?mode=ro" % G.local("bt").replace("\\", "/"), uri=True); km, ram = collections.defaultdict(float), collections.defaultdict(float); de, als = BU.le_gis()[3], set(R.al); tr = {t[1]: t[2] for t in TF if t[2] in als}
    dono = lambda cam, fid, al: tr.get(de[cam - 1].get(fid)) or (lambda a: a if a in als else "")(NOME_BT.get(al, al))
    for cam, fid, al, m in c.execute("select cam, fid, al, m from v where cam in (1, 2)"): (km if cam == 1 else ram)[dono(cam, fid, al)] += m
    def linhas():
        for cam, fid, al, g in c.execute("select cam, fid, al, g from v where cam in (1, 2)"): k = struct.unpack_from("<ii", g, 0)[1]; v = struct.unpack_from("<%di" % (2 * k), g, 8); yield (dono(cam, fid, al), cam == 2), [(v[i + 1] / 1e7, v[i] / 1e7) for i in range(0, 2 * k, 2)]
    return dict(km), dict(ram), linhas


def main():
    t0 = time.time(); diz = lambda *x: print("%5.0f s " % (time.time() - t0), *x, flush=True); novo = G.local("dados") + ".novo"; shutil.rmtree(novo, ignore_errors=True); os.makedirs(novo); arq = lambda n: os.path.join(novo, n)
    with open(os.path.join(G.RAIZ, "regras.json"), encoding="utf-8") as f: X = json.load(f)
    R, dgis = rede(); TF = C.trafos(); C.prepara(R, X["classe"]); C.corredores(R, X["classe"]); C.classifica(R, X["classe"]); TR.monta(R); p = TR.confere(R); diz("rede de %s, km por classe" % dgis, C.km(R), "problemas", p)
    if p: sys.exit("a rede não passou na conferência")
    sem = {m for m in R.mun if m} - set(PA.cadastro(R)[1])
    if sem: sys.exit("município do GIS sem nome na lista (base/municipios.json): " + ", ".join(sorted(sem)))
    base = max(glob.glob(os.path.join(G.local("os_status"), "OS_STATUS_*.parquet"))); dos = dt.datetime.strptime(re.search(r"_(\d{8})", os.path.basename(base))[1], "%Y%m%d").date()
    d = O.le_base(base, X); A = O.Achador(R, TF); FX, ULT = O.faixa(R, A, d, X); IN, ULTI = O.inspecao(R, A, d, X); GE = O.geradas(R, A, d, IN, dos); MA = O.executadas(R, A, d, X, {o["os"] for o in IN}); diz("OS de %s: faixa %d, inspeção %d, geradas %d, manutenção %d" % (dos, len(FX), len(IN), len(GE), len(MA)))
    NA, ate = [], None
    for a in range(2023, dos.year + 1): oc, u = N.le(G.local("critica"), a); NA += N.liga(R, A, oc); ate = u or ate
    diz("NAE até %s: %d" % (ate, len(NA))); QU = SV.queimadas(R, os.path.join(G.local("incendio"), "redes", "incendios.json"), os.path.join(G.local("incendio"), "focos", "al")); bt, ram, linhas = baixa_tensao(R, TF); diz("queimadas %d, focos %d, BT %.0f km, sem alimentador %.0f km, ramais %.0f km" % (len(QU["inc"]), len(QU["foco"]), sum(bt.values()) / 1000, bt.get("", 0) / 1000, sum(ram.values()) / 1000))
    M.rede(R, FX, ULT, IN, ULTI, arq("rede.pmtiles")); M.ativos(R, TF, arq("ativos.pmtiles")); M.baixa(linhas(), arq("bt.pmtiles")); M.municipios(arq("municipios.json"), .0011); diz("mapa")
    uc, cli = AT.clientes(R, TF, BU.le_gis()[2]); PD, dpe = PE.le(R, A); diz("clientes %d, solicitações %d" % (sum(c[0] for c in cli), len(PD)))
    f = X["faixa"]; PA.tudo(R, FX, ULT, novo, {"gis": str(dgis), "os": str(dos), "critica": str(ate)[:10], "_prazo": f["prazo_meses"], "_avisa": f["avisa_antes_meses"]}, bt, IN, ULTI, ram, cli); SV.tudo(R, IN, ULTI, GE, MA, NA, QU, novo, dos.year); NE.tudo(R, FX, ULT, IN, ULTI, novo, PD); AT.tudo(R, A, TF, novo, uc); diz("solicitações do app", PE.tudo(R, PD, novo)); IN_.tudo(novo); diz("trechos com NAE", IN_.nae_trecho(novo)); diz("municípios", IN_.municipios(R, FX, ULT, IN, ULTI, uc, TF, novo)); diz("prioridade", PR.tudo(novo, PR.abertas(R, FX))); diz("TMAE", TM.tudo(novo, G.local("tmae"), dos.year)); diz("painéis, serviços e rede da tela"); nb = BU.tudo(R, A, TF, d, novo); diz("busca", nb); diz("erros de cadastro do GIS", CA.tudo(R, A, TF, novo))
    with open(arq("resumo.json"), encoding="utf-8") as h: rs = json.load(h)
    with open(arq("tmae.json"), encoding="utf-8") as h: tm = json.load(h)["ate"]
    iso = lambda n: "%04d-%02d-%02d" % (n // 10000, n // 100 % 100, n % 100) if n else ""; rs["bases"].update(tmae=iso(tm), ss=iso(nb.get("ate ss", 0)), queimadas=max(o[1] for o in QU["inc"]) if QU["inc"] else "", focos=max(o[0] for o in QU["foco"])[:10] if QU["foco"] else "", pedidos=iso(dpe)); PA.grava(arq("resumo.json"), rs)      # até que dia vai cada base, para o menu do mapa
    with open(arq("versao.json"), "w") as h: json.dump({"v": time.strftime("%m%d%H%M")}, h)
    T = os.path.join(G.RAIZ, "testes"); vale = G.local("dados")
    for t in (["queda.py", vale, novo], ["numeros.py", novo], ["privacidade.py", novo]):
        if t[0] == "queda.py" and not os.path.isdir(vale): continue
        r = subprocess.run([sys.executable, "-X", "utf8", os.path.join(T, t[0]), *t[1:]], capture_output=True, text=True, encoding="utf-8"); diz(t[0], "ok" if not r.returncode else "FALHOU"); print(r.stdout[-3000:] if r.returncode else r.stdout.strip().splitlines()[-1])
        if r.returncode: sys.exit("não troquei os dados: %s ficou em %s" % (t[0], novo))
    if "--sem-trocar" in sys.argv: diz("pronto em", novo); return
    velho = vale + ".velho"; shutil.rmtree(velho, ignore_errors=True)
    if os.path.isdir(vale): os.replace(vale, velho)
    os.replace(novo, vale); diz("pronto")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if os.name == "nt": import ctypes; ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
    main()
