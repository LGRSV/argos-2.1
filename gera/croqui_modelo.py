# Faz croqui-modelo.js e polo-rota.js do 2.1 a partir dos do 2.0 (só leitura lá). Rodar de novo só se o modelo da Energisa mudar.
import base64, io, json, re, sys
from PIL import Image
sys.stdout.reconfigure(encoding='utf-8')
import os, gis as G
A20 = G.local('assets20') + '/'; SITE = os.path.join(G.RAIZ, 'site') + '/'      # pasta site/assets do 2.0, só leitura
j = lambda f: json.loads((s := open(A20 + f, encoding='utf-8').read())[s.index('{'):s.rindex('}') + 1])
P = {n: c if t == 't' else base64.b64decode(c) for n, t, c in j('croqui-modelo.js')['partes']}
P = {n: c.replace('\r\n', '\n') if isinstance(c, str) else c for n, c in P.items()}
def troca(n, *pares):
    for a, b in pares:
        k = len(re.findall(a, P[n], re.S)); assert k == 1, (n, a[:70], k); P[n] = re.sub(a, lambda m: m.expand(b) if '\\' in b else b, P[n], flags=re.S)

# fora o que não serve: ordem de cálculo (o Excel refaz), impressora, dados do SharePoint e propriedades
for n in [n for n in P if n.startswith(('customXml', 'docProps', 'xl/printerSettings', 'xl/calcChain', 'xl/media/image1', 'xl/media/image4'))]: del P[n]
P['[Content_Types].xml'] = re.sub(r'<Override PartName="/(?:customXml|docProps|xl/calcChain)[^>]*/>|<Default Extension="bin"[^>]*/>', '', P['[Content_Types].xml'])
P['_rels/.rels'] = re.sub(r'<Relationship Id="rId[234]"[^>]*/>', '', P['_rels/.rels'])
P['xl/_rels/workbook.xml.rels'] = re.sub(r'<Relationship Id="rId[5678]"[^>]*/>', '', P['xl/_rels/workbook.xml.rels'])
P['xl/worksheets/_rels/sheet1.xml.rels'] = re.sub(r'<Relationship Id="rId1"[^>]*/>', '', P['xl/worksheets/_rels/sheet1.xml.rels'])
troca('xl/workbook.xml', (r'<definedName name="_xlnm\._FilterDatabase".*?</definedName>', ''), (r'<calcPr calcId="191028"/>', '<calcPr calcId="191028" fullCalcOnLoad="1"/>'), (r'xWindow="28680" yWindow="-120"', 'xWindow="0" yWindow="0"'), (r'<xr:revisionPtr [^>]*/>', ''))
troca('xl/drawings/_rels/drawing1.xml.rels', (r'media/image1\.png', 'media/image1.jpeg'))

# células: {{campo}} é preenchido por croqui.js
sh = 'xl/worksheets/sheet1.xml'
def cel(ref, v, f=None, txt=False, s=None):
    global P
    m = re.search(rf'<c r="{ref}"((?: s="\d+")?)[^>]*?(?:/>|>(.*?)</c>)', P[sh], re.S); assert m, ref
    if f is None: g = re.search(r'<f[ >].*?</f>', m[2] or '', re.S); f = g[0] if g else ''
    elif f: f = '<f>' + f.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;') + '</f>'
    P[sh] = P[sh].replace(m[0], f'<c r="{ref}"{s and f" s={chr(34)}{s}{chr(34)}" or m[1]}{" t=" + chr(34) + "str" + chr(34) if txt else ""}>{f}<v>{v}</v></c>', 1)
for r, t in (('T4', 'Longitude Ativo Inicial'), ('T5', 'Latitude Ativo Inicial'), ('T7', 'Longitude Ativo Final'), ('T8', 'Latitude Ativo Final')): cel(r, t + ' (UTM {{fuso}} SIRGAS 2000)', txt=True)
for r, k in dict(U2='os', U3='ini', U6='fim', U9='al', U10='obra', U13='tipo').items(): cel(r, '{{%s}}' % k, txt=True, s={'U3': 34, 'U6': 34}.get(r))   # chave em formato de texto: quem digitar 0300... no Excel não perde o zero
for r, k in dict(U4='iniE', U5='iniN', U7='fimE', U8='fimN', U11='km', U12='desloc', G43='desloc', G44='km', G45='volta', G46='total', R45='km', Y23='y23', Y26='y26').items(): cel(r, '{{%s}}' % k)
for r in ('Y2', 'Y3', 'L41', 'T17', 'U17'): cel(r, '{{%s}}' % r, txt=True)
for r in ('X22', 'X24', 'X25', 'Y22', 'Y24', 'Y25'): cel(r, 0)
cel('X26', '{{leve}}', 'IF(U13="Expedita",U11,MIN(U11,{{mista}}))'); cel('X23', '{{pesada}}', 'ROUND(U11-X26,3)'); cel('R43', '{{leve}}', 'X26'); cel('R44', '{{pesada}}', 'X23')
cel('T18', '{{T18}}', 'IF(U13="Expedita",X26*1000,IF(X23<>0,(X23*15000)*0.8,""))'); cel('U18', '{{U18}}', 'IF(U13="Expedita","",IF(X23<>0,(X23*15000)*0.2,""))')
cel('I42', '{{texto}}', '{{formula}}', txt=True)
troca('xl/sharedStrings.xml', ('Poda de àrvore', 'Poda de árvore'), ('>descricao<', '>descrição<'))
# página: o croqui ocupa uma folha A4 deitada, com borda para a impressora não cortar, e o quadro de dados fica na folha seguinte (se a área de impressão valer, só sai o croqui)
troca(sh, (r'<sheetPr>.*?</sheetPr>', ''), *[(rf'<row r="{r}"[^>]*?(?:/>|>.*?</row>)', '') for r in (50, 51, 53, 55, 71)], (r'<dimension ref="A1:AC71"/>', '<dimension ref="A1:AC49"/>'))
PG = 'scale="49" orientation="landscape"/><colBreaks count="1" manualBreakCount="1"><brk id="18" max="1048575" man="1"/></colBreaks>'
# acabamento: abre no canto do croqui, rótulo inteiro na coluna T, borda sem falha, números da PREVISÃO sem corte e letra branca no quadro escuro
troca(sh, (r' topLeftCell="F1"', ''), (r'<selection activeCell="U3" sqref="U3"/>', '<selection activeCell="U2" sqref="U2"/>'), (r'(<col min="20" max="20" width=)"30"', r'\1"60"'), (r'(<col min="23" max="23" width=)"10.5546875"', r'\1"14"'), (r'(<col min="24" max="24" width=)"12.33203125"', r'\1"20"'), (r'(<row r="41"[^>]*? ht=)"17.25"', r'\1"21"'), (r'(<row r="42"[^>]*? ht=)"17.25"', r'\1"20"'), (r'scale="51" orientation="landscape" r:id="rId1"/>', PG + '<ignoredErrors><ignoredError sqref="U2:U10" numberStoredAsText="1"/></ignoredErrors>'),
      (r'<mergeCell ref="L41:O49"/>', '<mergeCell ref="L41:P49"/>'), (r'(<col min="21" max="21" width=)"67"', r'\1"72"'), (r'(<col min="25" max="25" width=)"24"', r'\1"30"'), (r'<c r="C4"', '<c r="A4" s="10"/><c r="C4"'), (r'<c r="Q46"/><c r="R46"/>', '<c r="Q46" s="39"/><c r="R46" s="37"/>'), (r'<c r="V1" s="18"/><c r="W1" s="18"/>', '<c r="V1" s="1"/><c r="W1" s="1"/>'))
st = 'xl/styles.xml'; xfs = re.search(r'<cellXfs.*?</cellXfs>', P[st], re.S)[0]; L = re.findall(r'<xf [^>]*?(?:/>|>.*?</xf>)', xfs, re.S); nf = int(re.search(r'<fonts count="(\d+)"', P[st])[1])
N = [x.replace('fontId="5" fillId="3"', f'fontId="{nf}" fillId="3"') for x in L]; N[40] = N[40].replace('vertical="top"', 'vertical="center"'); N[17] = N[17].replace('<alignment ', '<alignment vertical="top" '); assert sum(a != b for a, b in zip(L, N)) == 9, sum(a != b for a, b in zip(L, N))
tres = lambda x: re.sub(r'numFmtId="\d+"', 'numFmtId="166" applyNumberFormat="1"', x.replace(' applyNumberFormat="1"', ''), count=1); N[40] = tres(N[40]); novo = {}
for ref in 'U11 X22 X23 X24 X25 X26 G44 G45 G46'.split():               # km com 3 casas
    k = int(re.search(rf'<c r="{ref}" s="(\d+)"', P[sh])[1])
    if k not in novo: novo[k] = len(N); N.append(tres(N[k]))
    troca(sh, (rf'<c r="{ref}" s="{k}"', f'<c r="{ref}" s="{novo[k]}"'))
P[st] = P[st].replace(xfs, f'<cellXfs count="{len(N)}">' + ''.join(N) + '</cellXfs>')
troca(st, (r'<numFmts count="2">', '<numFmts count="3">'), (r'</numFmts>', '<numFmt numFmtId="166" formatCode="0.000"/></numFmts>'))
troca(st, (rf'<fonts count="{nf}"', f'<fonts count="{nf + 1}"'), (r'</fonts>', '<font><b/><sz val="14"/><color theme="0"/><name val="Trebuchet MS"/><family val="2"/></font></fonts>'))

# desenho: as duas etiquetas do satélite (c em cima, b embaixo) viram campos; saem as duas caixas vazias que sobravam
d = 'xl/drawings/drawing1.xml'
for nome in ('Texto Explicativo 1 8', 'CaixaDeTexto 4'):
    a = [x for x in re.findall(r'<xdr:(?:two|one)CellAnchor[^>]*>.*?</xdr:(?:two|one)CellAnchor>', P[d], re.S) if f'name="{nome}"' in x]; assert len(a) == 1 and not re.search(r'<a:t>', a[0]), nome; P[d] = P[d].replace(a[0], '')
for ref, k, de, col, off, y, in (('$Y$2', 'c', None, 8, 0, 100000), ('$Y$3', 'b', 7, 10, 1300000, 0)):
    a = next(x for x in re.findall(r'<xdr:twoCellAnchor[^>]*>.*?</xdr:twoCellAnchor>', P[d], re.S) if f'textlink="{ref}"' in x)
    b = a.replace(f'textlink="{ref}"', 'textlink="{{%sRef}}"' % k); b = re.sub(r'<a:t>.*?</a:t>', '<a:t>{{%sTxt}}</a:t>' % k, b, flags=re.S)
    for q, v in ((1, '{{%sy}}' % k), (2, '{{%sx}}' % k), (3, y), (4, 50000)): b = re.sub(rf'(name="adj{q}" fmla="val )-?\d+', rf'\g<1>{v}', b)   # a linha sai do meio da caixa e acaba no pino
    if de: b = re.sub(r'(<xdr:from><xdr:col>)\d+(</xdr:col><xdr:colOff>)\d+', rf'\g<1>{de}\g<2>0', b)
    b = re.sub(r'(<xdr:to><xdr:col>)\d+(</xdr:col><xdr:colOff>)\d+', rf'\g<1>{col}\g<2>{off}', b); P[d] = P[d].replace(a, b)
im = Image.open(io.BytesIO(P['xl/media/image3.png'])).convert('RGBA').resize((166, 240), Image.LANCZOS); o = io.BytesIO(); im.quantize(32).save(o, 'PNG', optimize=True); P['xl/media/image3.png'] = o.getvalue(); print('seta do norte', len(o.getvalue()))

out = ['// Croqui de limpeza de faixa: o modelo da Energisa aberto em partes, [nome, texto] ou [nome, base64, 1]. {{campo}} é preenchido por croqui.js.',
       '// U11 (km) e U13 (tipo) mandam: X26 é a Leve, X23 é o que sobra (Pesada), e os m², a previsão e a descrição acompanham quando alguém muda no Excel.', 'export default [']
for n, c in P.items():
    if isinstance(c, bytes): out.append(f"['{n}', '{base64.b64encode(c).decode()}', 1],"); continue
    out.append(f"['{n}', `{re.sub(r'([`\\]|[$](?=[{]))', r'\\\1', c)}`],")
open(SITE + 'croqui-modelo.js', 'w', encoding='utf-8', newline='\n').write('\n'.join(out) + '\n];\n')
campos = sorted(set(re.findall(r'\{\{(\w+)\}\}', ''.join(c for c in P.values() if isinstance(c, str))))); print(len(campos), campos); print({n: len(c) for n, c in P.items()})

# bases dos polos: o município vem pelo nome (o mesmo dos trechos do 2.1)
R = j('polo-rota.js'); M = {v[3]: v for v in json.load(open(SITE + '../base/municipios.json', encoding='utf-8')).values()}; nome = {k: v['nome'] for k, v in R['bases'].items()}
assert all(M[c][1] == nome[p] for c, p in R['mun'].items())
t = ['// Base de cada polo e os municípios que ela atende: daqui sai o deslocamento do croqui.', 'export const BASES = {']
for k, b in R['bases'].items(): t.append(f"  '{b['nome']}': {{la: {b['lat']}, lo: {b['lon']}, mun: [" + ', '.join("'" + M[c][0].replace("'", "\\'") + "'" for c, p in sorted(R['mun'].items(), key=lambda x: M[x[0]][0]) if p == k) + ']},')
open(SITE + 'polo-rota.js', 'w', encoding='utf-8', newline='\n').write('\n'.join(t) + '\n};\n')
