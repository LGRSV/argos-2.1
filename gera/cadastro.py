"""Passo 9 - Erros de cadastro do GIS que mexem no mapa ou nas contas (cadastro.json), para a equipe do GIS corrigir. O ARGOS não corrige o GIS: mostra.
{tipos: [[nome da aba, o que está errado, o que isso muda]], linhas: [[tipo, código, equipamento, alimentador, trecho, o que está no GIS, observação, lat, lon]]}"""
import collections, json, os, re
import gis as G
from classe import VAZIO

NOME = {"FU": "Fusível", "FR": "Fusível religador", "RD": "Religador", "CF": "Chave faca", "CT": "Chave tripolar", "IS": "Interruptora", "TR": "Transformador"}
TIPOS = [("Elo não aguenta a carga", "O elo escrito aguenta menos de um quinto da carga dos trafos que estão depois dele", "O ARGOS ignora o elo e não abre T3 nessa chave"),
         ("Elo sem a vírgula", "Está 05H, 06H... e o certo é 0,5H, 0,6H", "O ARGOS lê com a vírgula"),
         ("Religador com elo", "Religador não tem elo, e o cadastro tem um escrito", "O ARGOS ignora o elo"),
         ("Elo fora do padrão", "O elo não é número seguido de K, H ou T, nem lâmina", "Sem elo que valha, a chave não abre T3"),
         ("Faca com elo", "Chave faca ou tripolar com elo escrito", "O ARGOS trata como faca, sem elo"),
         ("Aberta ou fechada", "O estado normal e o desenho da chave não combinam, ou estão vazios", "Muda por onde a energia passa"),
         ("Chave antiga no cadastro", "A chave trocada continua aberta no cadastro ao lado da nova, com o mesmo final de número", "OS e inspeção ainda citam a antiga; o ARGOS usa a nova"),
         ("Trafo com alimentador errado", "O alimentador do trafo está vazio ou não é o da rede em que ele está ligado", "O ARGOS usa o alimentador da rede"),
         ("Ativo que não está no GIS", "OS ou NAE cita um ativo que o GIS não tem", "Conta na linha Sem lugar no mapa"),
         ("Trafo longe da rede", "O trafo está a mais de 60 m de qualquer linha", "Não entra em nenhum trecho"),
         ("Alimentador sem disjuntor", "O GIS não tem o disjuntor de saída do alimentador", "O começo da rede é estimado pela subestação ou pelo suprimento"),
         ("NAE em outro alimentador", "A Crítica registra a ocorrência num alimentador e o ativo está em outro no GIS", "A NAE conta no alimentador em que o ativo está hoje")]


def tudo(R, A, TF, pasta):
    L = []; tr = lambda s: R.trechos[R.trecho[s]]["nome"] if s is not None else ""; ll = lambda xy: [round(v, 6) for v in G.utm_ll(*xy)]; pad = re.compile(r"^\d+([.,]\d+)?[KHT]$"); num = lambda x: ("%.0f" % x).replace(".", ",")
    def poe(i, n, tipo, al, s, tem, obs, xy): L.append([i, n, NOME.get(tipo, "Chave"), al, tr(s), tem, obs, *(ll(xy) if xy else ("", ""))])
    for n, c in sorted(R.chave.items()):
        s = A.abre.get(n); s = s if s is not None else next(iter(R.adj.get(c["no"], ())), None); e, t, al = R.elo[n], c["tipo"], R.al[s] if s is not None else c["al"]; x = (n, t, al, s)
        if n in R.elo_ruim: k, a = R.carga[n]; poe(0, *x, e, "carga de %s kVA depois dele; o elo aguenta %s kVA" % (num(k), num(a)), c["xy"])
        if re.fullmatch(r"0\d[KHT]", e): poe(1, *x, e, "deve ser 0,%s" % e[1:], c["xy"])
        if t == "RD" and pad.match(e): poe(2, *x, e, "", c["xy"])
        elif t in ("FU", "FR", "IS") and e not in VAZIO and not pad.match(e): poe(3, *x, e, "", c["xy"])
        elif t in ("CF", "CT") and pad.match(e): poe(4, *x, e, "", c["xy"])
        if c["aberta"] and (k := A.certo(A.sem0(n), al)) != A.sem0(n): poe(6, *x, "aberta", "trocada pela " + A.nome[k], c["xy"])
    for i, n, normal, sub, g in G.base("rede_gsa_eto.gpkg").execute('select Id, Name, "Estado Normal", "Style Subcode", geom from equipamentos_isolacao where "Tipo de Rede"=\'MV\''):
        q = (sub or "").replace(" ", ""); na = ",NA" in q or q.endswith(",Open"); nf = ",NF" in q or q.endswith(",Closed")
        if n in R.chave and (normal == "Open" and nf or normal == "Closed" and na or not normal): c = R.chave[n]; s = next(iter(R.adj.get(c["no"], ())), None); poe(5, n, c["tipo"], R.al[s] if s is not None else c["al"], s, "estado: %s; desenho: %s" % ({"Open": "aberta", "Closed": "fechada"}.get(normal, "vazio"), "aberta" if na else "fechada" if nf else "vazio"), "", c["xy"])
    for i, n, al, bloco, kva, xy, dono, _ in TF:
        no = A.id.get(str(i)); s = next((s for s in R.adj.get(no, ()) if R.up[s] != no), None) if no is not None else None
        if s is not None and al != R.al[s]: poe(7, n, "TR", R.al[s], s, al or "vazio", "o da rede é " + R.al[s], xy)
    from ativos import no_vao
    for t, s in zip(TF, no_vao(R, [(t[1], t[2], t[3], t[5]) for t in TF])):
        if s is None: poe(9, t[1], "TR", t[2], None, "longe da linha", "", t[5])
    for a, (n, origem) in sorted(R.fonte.items()):
        if origem != "disjuntor": L.append([10, a, "Alimentador", a, "T1", "sem disjuntor", "começo estimado: " + origem, *ll(R.xy[n])])
    sem = collections.defaultdict(lambda: [0, 0]); outro = collections.Counter()
    for f in sorted(os.listdir(pasta + "/sv")):
        with open(f"{pasta}/sv/{f}", encoding="utf-8") as h: S = json.load(h)
        for q, j, k in (("man", 4, 0), ("nae", 9, 1)):
            for r in S[q]:
                p = S["pt"][r[j]]
                if not p[1] and p[0]: sem[p[0], f[:-5]][k] += 1
                if k and r[10]: outro[p[0], r[10], f[:-5], *p[1:3]] += 1
    for (n, al), (m, v) in sorted(sem.items(), key=lambda x: -sum(x[1])): L.append([8, n, "", al, "", "não existe", " e ".join(t for t in ("%d manutenções" % m if m > 1 else "1 manutenção" if m else "", "%d NAE" % v if v else "") if t), "", ""])
    for (n, de, al, la, lo), q in sorted(outro.items(), key=lambda x: -x[1]): L.append([11, n, "", al, "", al, "na Crítica: %s, %d NAE desde 2023" % (de, q), la or "", lo or ""])
    with open(pasta + "/cadastro.json", "w", encoding="utf-8") as f: json.dump(dict(tipos=TIPOS, linhas=L), f, ensure_ascii=False, separators=(",", ":"))
    return dict(collections.Counter(TIPOS[x[0]][0] for x in L))
