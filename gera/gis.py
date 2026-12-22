"""Leitura do GIS (GeoPackage) sem instalar nada: só sqlite3, sempre em modo leitura."""
import json, math, os, sqlite3, struct, unicodedata
import numba, numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__)); RAIZ = os.path.dirname(AQUI)
ENV = {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}


def local(chave):
    """Caminhos das bases neste PC: local.json, que não vai para o repositório (modelo em local.exemplo.json)."""
    with open(os.path.join(RAIZ, "local.json"), encoding="utf-8") as f:
        return json.load(f)[chave]


def base(arquivo, pasta=None):
    return sqlite3.connect("file:%s?mode=ro" % os.path.join(pasta or local("gis"), arquivo).replace(os.sep, "/"), uri=True)


def _wkb(b, o):
    e = "<" if b[o] == 1 else ">"; t = struct.unpack_from(e + "I", b, o + 1)[0]; o += 5
    dims = 2 + {0: 0, 1: 1, 2: 1, 3: 2}[t // 1000]; t %= 1000
    def pts(o):
        n = struct.unpack_from(e + "I", b, o)[0]; v = struct.unpack_from(e + "%dd" % (n * dims), b, o + 4)
        return list(zip(v[::dims], v[1::dims])), o + 4 + 8 * n * dims
    if t == 1: return [[struct.unpack_from(e + "dd", b, o)]], o + 8 * dims
    if t == 2: p, o = pts(o); return [p], o
    n = struct.unpack_from(e + "I", b, o)[0]; o += 4; s = []
    for _ in range(n):
        if t == 3: p, o = pts(o); s.append(p)
        else: p, o = _wkb(b, o); s += p
    return s, o


def geom(b):
    """Geometria do GeoPackage -> lista de linhas ou anéis [[(x, y), ...]]."""
    return _wkb(b, 8 + ENV[b[3] >> 1 & 7])[0] if b and b[:2] == b"GP" and not b[3] & 16 else []


# UTM 22 sul (SIRGAS 2000) <-> latitude e longitude
_a, _f = 6378137.0, 1 / 298.257222101; _e2 = _f * (2 - _f); _ep = _e2 / (1 - _e2); _k = 0.9996; _e1 = (1 - math.sqrt(1 - _e2)) / (1 + math.sqrt(1 - _e2))


def utm_ll(x, y):
    x -= 500000.0; mu = (y - 1e7) / _k / (_a * (1 - _e2 / 4 - 3 * _e2 ** 2 / 64 - 5 * _e2 ** 3 / 256))
    p = (mu + (3 * _e1 / 2 - 27 * _e1 ** 3 / 32) * math.sin(2 * mu) + (21 * _e1 ** 2 / 16 - 55 * _e1 ** 4 / 32) * math.sin(4 * mu)
         + 151 * _e1 ** 3 / 96 * math.sin(6 * mu) + 1097 * _e1 ** 4 / 512 * math.sin(8 * mu))
    s, c, t = math.sin(p), math.cos(p), math.tan(p); n = _a / math.sqrt(1 - _e2 * s * s); t1, c1 = t * t, _ep * c * c
    r = _a * (1 - _e2) / (1 - _e2 * s * s) ** 1.5; d = x / (n * _k)
    la = p - n * t / r * (d * d / 2 - (5 + 3 * t1 + 10 * c1 - 4 * c1 * c1 - 9 * _ep) * d ** 4 / 24 + (61 + 90 * t1 + 298 * c1 + 45 * t1 * t1 - 252 * _ep - 3 * c1 * c1) * d ** 6 / 720)
    lo = (d - (1 + 2 * t1 + c1) * d ** 3 / 6 + (5 - 2 * c1 + 28 * t1 - 3 * c1 * c1 + 8 * _ep + 24 * t1 * t1) * d ** 5 / 120) / c
    return math.degrees(la), -51 + math.degrees(lo)


def ll_utm(la, lo):
    p = math.radians(la); n = _a / math.sqrt(1 - _e2 * math.sin(p) ** 2); t = math.tan(p) ** 2; c = _ep * math.cos(p) ** 2; A = math.cos(p) * math.radians(lo + 51)
    m = _a * ((1 - _e2 / 4 - 3 * _e2 ** 2 / 64 - 5 * _e2 ** 3 / 256) * p - (3 * _e2 / 8 + 3 * _e2 ** 2 / 32 + 45 * _e2 ** 3 / 1024) * math.sin(2 * p)
              + (15 * _e2 ** 2 / 256 + 45 * _e2 ** 3 / 1024) * math.sin(4 * p) - 35 * _e2 ** 3 / 3072 * math.sin(6 * p))
    return (_k * n * (A + (1 - t + c) * A ** 3 / 6 + (5 - 18 * t + t * t + 72 * c - 58 * _ep) * A ** 5 / 120) + 5e5,
            _k * (m + n * math.tan(p) * (A * A / 2 + (5 - t + 9 * c + 4 * c * c) * A ** 4 / 24 + (61 - 58 * t + t * t + 600 * c - 330 * _ep) * A ** 6 / 720)) + 1e7)


def srs(con, tabela):
    return con.execute("select srs_id from gpkg_geometry_columns where table_name=?", (tabela,)).fetchone()[0]


def ll(s, p):
    return utm_ll(*p) if s == 31982 else (p[1], p[0])


def sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFKD", str(s or "").upper()) if not unicodedata.combining(c)).strip()


_AC = None


def bonito(nome):
    """'SE GUARAI II' -> 'Guaraí II': acento pelo nome oficial do município, algarismo romano em maiúscula."""
    global _AC
    if _AC is None:
        with open(os.path.join(RAIZ, "base", "municipios.json"), encoding="utf-8") as f: _AC = {k: v[0] for k, v in json.load(f).items() if v[1]}
        _AC.update({"ALIANCA": "Aliança", "PALMEIROPOLIS": "Palmeirópolis", "PARAISO": "Paraíso", "CRISTALANDIA": "Cristalândia", "AXIXA": "Axixá", "ITAPORA": "Itaporã", "PARANA": "Paranã", "DIANOPOLIS": "Dianópolis", "CONCEICAO": "Conceição", "SAO": "São", "TRES": "Três", "MARILANDIA": "Marilândia", "AUGUSTINOPOLIS": "Augustinópolis", "PINHEIROPOLIS": "Pinheirópolis", "CRIXAS": "Crixás", "BIELANDIA": "Bielândia", "SITIO": "Sítio", "JOAO": "João", "BASICA": "Básica", "TECNICA": "Técnica", "MOVEL": "Móvel", "FATIMA": "Fátima", "INDUSTRIAL": "Industrial"})
    n = sem_acento(nome); n = n[3:] if n.startswith("SE ") else n; r, p = "", n.split()
    while p:
        k = next((i for i in range(len(p), 0, -1) if " ".join(p[:i]) in _AC), 0); w = _AC[" ".join(p[:k])] if k else p[0] if p[0] in ("I", "II", "III", "IV", "V", "UHE", "PCH", "SU", "LT", "KV") else p[0].lower() if p[0] in ("DO", "DA", "DE", "DOS", "DAS") else p[0].capitalize(); r += " " + w; p = p[k or 1:]
    return r.strip()


class Areas:
    """Polígonos com nome (municípios, zonas urbanas): em qual deles cada ponto está. Contas compiladas (numba)."""

    def __init__(self, con, tabela, tipo=None):
        s = srs(con, tabela); self.nomes, P, ini, bb = [], [], [0], []
        for nome, blob in con.execute('select Name, geom from "%s"%s' % (tabela, " where Tipo=?" if tipo else ""), (tipo,) if tipo else ()):
            for anel in geom(blob):
                r = np.array([ll(s, q) for q in anel]); P.append(r); ini.append(ini[-1] + len(r)); self.nomes.append(sem_acento(nome)); bb.append((*r.min(0), *r.max(0)))
        self.P, self.ini, self.bb = np.concatenate(P), np.array(ini), np.array(bb)

    def varios(self, pts):
        """Índice do polígono de cada ponto (lat, lon), -1 se nenhum. O nome é nomes[índice]."""
        return _onde(np.asarray(pts, float), self.P, self.ini, self.bb)

    def onde(self, la, lo):
        k = self.varios([(la, lo)])[0]; return self.nomes[k] if k >= 0 else None


@numba.njit(parallel=True, cache=True)
def _onde(Q, P, ini, bb):
    out = np.full(len(Q), -1, np.int32)
    for i in numba.prange(len(Q)):
        la, lo = Q[i]
        for k in range(len(bb)):
            if la < bb[k, 0] or la > bb[k, 2] or lo < bb[k, 1] or lo > bb[k, 3]: continue
            d = False; j = ini[k + 1] - 1
            for v in range(ini[k], ini[k + 1]):
                y, x, y1, x1 = P[v, 0], P[v, 1], P[j, 0], P[j, 1]
                if (x > lo) != (x1 > lo) and la < (y1 - y) * (lo - x) / ((x1 - x) or 1e-12) + y: d = not d
                j = v
            if d: out[i] = k; break
    return out


def oficial(R):
    """Troca o código digitado na OS (sem o zero da frente) pelo do cadastro: '300918007' -> '0300918007'. Aceita lista separada por vírgula."""
    m = {n.lstrip("0"): n for n in R.chave}; return lambda s: ", ".join(m.get(p.lstrip("0"), p) for p in s.split(", ")) if isinstance(s, str) and s else s
