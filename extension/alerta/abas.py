"""Foca uma aba já aberta do Firefox pela Acessibilidade do macOS (o Firefox não aceita AppleScript para abas).
Só lê os títulos e o site das abas para achar a pedida; nada é guardado nem mostrado."""
import re
import subprocess
import time

from . import sessao

FIREFOX = "org.mozilla.firefox"


class SemPermissao(RuntimeError):
    pass


def _ler(ax, el, nome):
    erro, valor = ax.AXUIElementCopyAttributeValue(el, nome, None)
    return None if erro else valor


def combina(titulo, nome):
    # "(6) WhatsApp" e "Música | YouTube Music" valem; "Como usar o WhatsApp no PC" não; "YouTube Music" não é o "YouTube"
    t, n = re.sub(r"^\(\d+\)\s*", "", str(titulo or "")).strip().casefold(), nome.strip().casefold()
    return bool(n) and (t == n or t.endswith(("| " + n, "- " + n, "– " + n)) or (t.startswith(n + " ") and t != n + " music"))


def _abas(ax, janela):
    fila = [(janela, 0)]
    while fila:
        el, fundo = fila.pop(0)
        papel = _ler(ax, el, "AXRole")
        if papel == "AXWebArea":
            continue
        if papel == "AXTabGroup":
            for aba in _ler(ax, el, "AXChildren") or ():
                if _ler(ax, aba, "AXRole") == "AXRadioButton":
                    yield aba
        elif fundo < 8:
            fila += [(f, fundo + 1) for f in _ler(ax, el, "AXChildren") or ()]


def focar(nome, url=""):
    """True se achou e focou a aba, False se ela não está aberta."""
    import ApplicationServices as ax
    import objc
    from AppKit import NSRunningApplication

    if not ax.AXIsProcessTrusted():
        raise SemPermissao
    with objc.autorelease_pool():
        apps = NSRunningApplication.runningApplicationsWithBundleIdentifier_(FIREFOX)
        if not apps:
            return False
        app = ax.AXUIElementCreateApplication(int(apps[0].processIdentifier()))
        ax.AXUIElementSetMessagingTimeout(app, 1)
        # O Firefox só monta a árvore de acessibilidade quando alguém pede: a primeira vez leva um instante
        ax.AXUIElementSetAttributeValue(app, "AXEnhancedUserInterface", True)
        try:
            limite = time.monotonic() + 4
            while True:
                do_site = sessao.titulos(url)
                vistas = [(janela, list(_abas(ax, janela))) for janela in _ler(ax, app, "AXWindows") or ()]
                vistas = [(janela, abas) for janela, abas in vistas if abas]
                achou = None
                for janela, abas in vistas:
                    for aba in abas:
                        titulo = _ler(ax, aba, "AXTitle")
                        if sessao.limpo(titulo) in do_site or combina(titulo, nome):
                            achou = achou or (janela, aba)
                for janela, abas in vistas if not achou else ():
                    lugar = sessao.posicao(url, len(abas))
                    if lugar is not None:
                        achou = achou or (janela, abas[lugar])
                if achou:
                    janela, aba = achou
                    ax.AXUIElementSetAttributeValue(janela, "AXMinimized", False)
                    ax.AXUIElementPerformAction(janela, "AXRaise")
                    if ax.AXUIElementPerformAction(aba, "AXPress"):
                        raise RuntimeError("O Firefox não deixou trocar de aba")
                    subprocess.run(["/usr/bin/open", "-b", FIREFOX], check=True, timeout=10)
                    return True
                if vistas or time.monotonic() > limite:
                    return False
                time.sleep(0.25)
        finally:
            ax.AXUIElementSetAttributeValue(app, "AXEnhancedUserInterface", False)
