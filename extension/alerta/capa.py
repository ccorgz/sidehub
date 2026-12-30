"""Capa da música quando o player não entrega nenhuma ao macOS (o Firefox falha nisso em parte das músicas).

Troca, só em memória, a busca de capa da extensão Tocando agora: primeiro a do sistema; sem ela, procura
por título e artista no iTunes e, se não achar, no Deezer. Sem artista (vídeo, reunião) nada é procurado."""
import asyncio
import re
import unicodedata
from urllib.parse import urlparse

FONTES = ("itunes", "deezer")
HOSTS = (".mzstatic.com", ".dzcdn.net")
MAXIMO = 2_000_000


def simples(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode() or str(s or "")
    s = re.sub(r"[\(\[].*?[\)\]]", " ", s.casefold())
    return re.sub(r"[^\w]+", " ", re.sub(r"\b(feat|ft)\b.*", " ", s)).strip()


def confere(titulo, artista, t, a):
    """Mesmo título e ao menos um artista em comum: capa errada é pior que nenhuma."""
    if not simples(titulo) or simples(titulo) != simples(t):
        return False
    partes = lambda x: {simples(p) for p in re.split(r",|&|\bx\b| e | and |feat\.?|ft\.?", str(x or ""), flags=re.I)} - {""}
    return bool(partes(artista) & partes(a)) or simples(artista) == simples(a) != ""


async def _json(http, url, params):
    async with http.get(url, params=params, timeout=4) as r:
        return await r.json(content_type=None) if r.status == 200 else {}


async def _endereco(http, fonte, titulo, artista):
    busca = f"{artista} {titulo}"
    if fonte == "itunes":
        j = await _json(http, "https://itunes.apple.com/search", {"term": busca, "entity": "song", "limit": "8"})
        for r in j.get("results") or []:
            if confere(titulo, artista, r.get("trackName"), r.get("artistName")) and r.get("artworkUrl100"):
                return r["artworkUrl100"].replace("100x100bb", "600x600bb")
    else:
        j = await _json(http, "https://api.deezer.com/search", {"q": busca, "limit": "8"})
        for r in j.get("data") or []:
            if confere(titulo, artista, r.get("title"), (r.get("artist") or {}).get("name")):
                return (r.get("album") or {}).get("cover_big")
    return None


async def procurar(http, titulo, artista):
    for fonte in FONTES:
        try:
            url = await _endereco(http, fonte, titulo, artista)
            alvo = urlparse(url or "")
            if alvo.scheme != "https" or not (alvo.hostname or "").endswith(HOSTS):
                continue
            async with http.get(url, allow_redirects=False, timeout=4) as r:
                tipo = r.headers.get("Content-Type", "").split(";")[0]
                if r.status != 200 or tipo not in ("image/jpeg", "image/png", "image/webp"):
                    continue
                dados = await r.content.read(MAXIMO + 1)
                while len(dados) <= MAXIMO and (mais := await r.content.read(65536)):
                    dados += mais
                if 0 < len(dados) <= MAXIMO:
                    return dados, tipo
        except (OSError, asyncio.TimeoutError, ValueError, AttributeError, TypeError):
            continue
    return None


def instalar(media, http):
    """Pode ser chamada sempre: só age uma vez por backend, e de novo se a extensão for recarregada."""
    backend = getattr(media, "backend", None)
    original = getattr(backend, "art", None)
    if original is None or getattr(original, "da_alerta", False):
        return
    achadas = {}

    async def art(prefer):
        achou = await original(prefer)
        if achou:
            return achou
        # O DashHub guardaria "sem capa" até a música acabar, mesmo que o Firefox a publique logo depois
        if getattr(backend, "art_cache", None):
            backend.art_cache = (None, None)
        m = await backend.read(prefer) or {}
        titulo, artista = m.get("title"), m.get("artist")
        if not titulo or not artista:
            return None
        chave = (titulo, artista)
        if chave not in achadas:
            capa = await procurar(http, titulo, artista)
            if capa is None:
                return None
            while len(achadas) >= 20:
                achadas.pop(next(iter(achadas)))
            achadas[chave] = capa
        return achadas[chave]

    art.da_alerta = True
    backend.art = art
