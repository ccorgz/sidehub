"""O site de cada aba do Firefox, lido do arquivo de sessão que o próprio Firefox grava a cada 15 segundos.

O título não basta: numa playlist, a aba do YouTube Music se chama só pelo nome dela. Fica na memória apenas
o endereço resumido (site e, no Gmail, a conta) e o título; nada é guardado, publicado nem enviado."""
import glob
import json
import os
import re
from urllib.parse import urlsplit

PASTA = os.path.expanduser("~/Library/Application Support/Firefox/Profiles/*/sessionstore-backups/recovery.jsonlz4")
_lido = (None, [])


def site(url):
    """https://mail.google.com/mail/u/0/#inbox -> mail.google.com/mail/u/0"""
    u = urlsplit(url or "")
    conta = re.match(r"/mail/u/\d+(?=/|$)", u.path)
    return (u.hostname or "").removeprefix("www.") + (conta[0] if conta else "") if u.scheme == "https" else ""


def limpo(titulo):
    return re.sub(r"^\(\d+\)\s*", "", str(titulo or "")).strip().casefold()


def _abrir(d):
    """mozLz4: um bloco LZ4 com 12 bytes de cabeçalho."""
    if d[:8] != b"mozLz40\0":
        raise ValueError("formato desconhecido")
    i, fim, o = 12, len(d), bytearray()
    while i < fim:
        marca = d[i]
        i += 1
        n = marca >> 4
        if n == 15:
            while True:
                b = d[i]
                i += 1
                n += b
                if b < 255:
                    break
        o += d[i:i + n]
        i += n
        if i >= fim:
            break
        volta = d[i] | d[i + 1] << 8
        i += 2
        m = marca & 15
        if m == 15:
            while True:
                b = d[i]
                i += 1
                m += b
                if b < 255:
                    break
        m += 4
        p = len(o) - volta
        if volta >= m:
            o += o[p:p + m]
        else:
            o += (bytes(o[p:]) * (m // volta + 1))[:m]
    return bytes(o)


def janelas():
    """[[(site, título), ...] por janela]; lista vazia se não der para ler."""
    global _lido
    try:
        arquivo = max(glob.glob(PASTA), key=os.path.getmtime)
        marca = (arquivo, os.path.getmtime(arquivo))
        if _lido[0] != marca:
            with open(arquivo, "rb") as f:
                dados = json.loads(_abrir(f.read()))
            saida = []
            for j in dados.get("windows") or []:
                abas = []
                for a in j.get("tabs") or []:
                    paginas = a.get("entries") or []
                    if a.get("hidden"):
                        continue
                    e = paginas[min(max(a.get("index") or len(paginas), 1), len(paginas)) - 1] if paginas else {}
                    abas.append((site(e.get("url")), limpo(e.get("title"))))
                saida.append(abas)
            _lido = (marca, saida)
        return _lido[1]
    except (OSError, ValueError, IndexError, KeyError, TypeError, AttributeError):
        return []


def titulos(url):
    """Os títulos das abas abertas nesse site."""
    alvo = site(url)
    return {t for j in janelas() for s, t in j if alvo and s == alvo and t}


def posicao(url, total):
    """Lugar da primeira aba do site numa janela com esse total de abas: serve quando o título mudou há poucos segundos."""
    alvo = site(url)
    lugares = [next((i for i, (s, _) in enumerate(j) if s == alvo), None) for j in janelas() if alvo and len(j) == total]
    return lugares[0] if len(lugares) == 1 else None
