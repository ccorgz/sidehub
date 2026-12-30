"""O que a extensão faz direto no Mac: app da frente, ditado do Claude ou do Claude Alerta e volume do Firefox."""
import ctypes
import json
import os
import re
import subprocess
import time

from . import abas

CLAUDE = "com.anthropic.claudefordesktop"
VOZ = os.path.expanduser("~/.claude-alerta/voz.json")
MUSICA = os.path.expanduser("~/Library/Application Support/VolumeMusica")
APP_MUSICA = os.path.expanduser("~/Applications/Volume da Música.app")
LIGAR = re.compile(r"(dictate|ditar|start dictation|iniciar ditado)\b", re.I)
PARAR = re.compile(r"(stop dictation|(parar|encerrar) (o )?ditado)\b", re.I)
APPS = {CLAUDE: "claude", abas.FIREFOX: "firefox"}


def _json(caminho):
    try:
        with open(caminho, encoding="utf-8") as f:
            j = json.load(f)
        return j if isinstance(j, dict) else {}
    except (OSError, ValueError):
        return {}


def _vivo(pid):
    try:
        os.kill(int(pid), 0)
        return True
    except (OSError, TypeError, ValueError):
        return False


def _app_ax(pid):
    import ApplicationServices as ax

    if not ax.AXIsProcessTrusted():
        raise abas.SemPermissao
    app = ax.AXUIElementCreateApplication(int(pid))
    ax.AXUIElementSetMessagingTimeout(app, 1)
    return ax, app


def frente():
    """(bundle, pid) do app com a janela da frente. O NSWorkspace fica parado no tempo sem um laço de eventos; a lista de janelas não."""
    import objc
    from AppKit import NSRunningApplication
    from Quartz import CGWindowListCopyWindowInfo, kCGNullWindowID, kCGWindowListExcludeDesktopElements, kCGWindowListOptionOnScreenOnly

    with objc.autorelease_pool():
        for j in CGWindowListCopyWindowInfo(kCGWindowListOptionOnScreenOnly | kCGWindowListExcludeDesktopElements, kCGNullWindowID) or ():
            b = j.get("kCGWindowBounds") or {}
            if j.get("kCGWindowLayer") or j.get("kCGWindowAlpha") == 0 or b.get("Width", 0) < 80 or b.get("Height", 0) < 80:
                continue
            pid = int(j["kCGWindowOwnerPID"])
            app = NSRunningApplication.runningApplicationWithProcessIdentifier_(pid)
            if app is not None and app.activationPolicy() == 0:
                return str(app.bundleIdentifier() or app.localizedName() or ""), pid
    return "", 0


def ativo(sites):
    """O nome aceso nos atalhos: o app da frente ou, no Firefox, o site da aba quando algum atalho é dela."""
    bundle, pid = frente()
    nome = APPS.get(bundle, bundle.lower().rpartition(".")[2])
    if bundle == abas.FIREFOX and sites:
        try:
            ax, app = _app_ax(pid)
            janela = abas._ler(ax, app, "AXFocusedWindow") or abas._ler(ax, app, "AXMainWindow")
            titulo = re.sub(r"\s+[—-]\s+[^—-]*$", "", str(abas._ler(ax, janela, "AXTitle") or "")) if janela is not None else ""
            achou = next((s for s in sites if abas.combina(titulo, s)), None) or next((s for s, url in sites.items() if abas.sessao.limpo(titulo) in abas.sessao.titulos(url)), None)
            nome = achou.casefold() if achou else nome
        except abas.SemPermissao:
            pass
    return {nome: True} if nome else {}


def abrir_app(caminho):
    if not caminho.endswith(".app") or not os.path.isdir(caminho):
        raise RuntimeError("Escolha um aplicativo do Mac (.app)")
    subprocess.run(["/usr/bin/open", "-a", caminho], check=True, timeout=10)


def avisar(nome):
    from Foundation import NSDistributedNotificationCenter

    NSDistributedNotificationCenter.defaultCenter().postNotificationName_object_userInfo_deliverImmediately_(nome, None, None, True)


class Microfone:
    """Um botão só: no Claude usa o ditado do próprio Claude; em qualquer outro app, o do Claude Alerta."""

    def __init__(self):
        self.claude, self.pid = None, 0

    def _botoes(self, ax, app):
        """(ligar, parar) na tela do Claude. Gravando, ele troca os "Dictate" por um "Stop dictation"."""
        ligar, parar = [], []
        fila = [j for j in (abas._ler(ax, app, "AXFocusedWindow") or abas._ler(ax, app, "AXMainWindow"),) if j is not None]
        limite = time.monotonic() + 4
        while fila and time.monotonic() < limite:
            el = fila.pop(0)
            if abas._ler(ax, el, "AXRole") in ("AXCheckBox", "AXButton"):
                nome = str(abas._ler(ax, el, "AXTitle") or abas._ler(ax, el, "AXDescription") or "")
                if PARAR.match(nome):
                    parar.append(el)
                elif LIGAR.match(nome):
                    (parar if abas._ler(ax, el, "AXValue") in (1, True) else ligar).append(el)
            fila += abas._ler(ax, el, "AXChildren") or ()
        return ligar, parar

    def _achar(self, pid):
        ax, app = _app_ax(pid)
        ax.AXUIElementSetAttributeValue(app, "AXManualAccessibility", True)
        limite = time.monotonic() + 3
        while True:
            ligar, parar = self._botoes(ax, app)
            if ligar or parar or time.monotonic() > limite:
                break
            time.sleep(0.3)
        if len(ligar) > 1:
            # Tela dividida: o microfone mais perto do campo em que a pessoa está
            foco = self._centro(ax, abas._ler(ax, app, "AXFocusedUIElement"))
            if foco:
                ligar.sort(key=lambda el: sum((a - b) ** 2 for a, b in zip(self._centro(ax, el) or (1e6, 1e6), foco)))
        return (ligar[0] if ligar else None), (parar[0] if parar else None)

    @staticmethod
    def _centro(ax, el):
        if el is None:
            return None
        p, t = abas._ler(ax, el, "AXPosition"), abas._ler(ax, el, "AXSize")
        if p is None or t is None:
            return None
        _, p = ax.AXValueGetValue(p, ax.kAXValueCGPointType, None)
        _, t = ax.AXValueGetValue(t, ax.kAXValueCGSizeType, None)
        return p.x + t.width / 2, p.y + t.height / 2

    def _claude_ligado(self):
        """Só olha enquanto o ditado ligado por aqui estiver no ar; acaba quando o "Stop dictation" some, inclusive se a pessoa parou no Mac."""
        if self.claude is None:
            return False
        import ApplicationServices as ax

        if PARAR.match(str(abas._ler(ax, self.claude, "AXTitle") or abas._ler(ax, self.claude, "AXDescription") or "")):
            return True
        _, app = _app_ax(self.pid)
        _, parar = self._botoes(ax, app)
        self.claude = parar[0] if parar else None
        return bool(parar)

    def estado(self):
        if self._claude_ligado():
            return dict(onde="claude", ligado=True, texto="")
        v = _json(VOZ)
        if v.get("fase") == "ditando" and _vivo(v.get("pid")):
            return dict(onde="alerta", ligado=True, texto=str(v.get("texto") or "")[-160:])
        return dict(onde="", ligado=False, texto="")

    def alternar(self):
        import ApplicationServices as ax

        agora = self.estado()
        if agora["onde"] == "claude":
            ax.AXUIElementPerformAction(self.claude, "AXPress")
            time.sleep(0.5)
            return
        if agora["onde"] != "alerta":
            bundle, pid = frente()
            if bundle == CLAUDE:
                ligar, parar = self._achar(pid)
                if parar is None and ligar is None:
                    raise RuntimeError("Não achei o microfone nesta tela do Claude: abra uma conversa")
                if ax.AXUIElementPerformAction(ligar if parar is None else parar, "AXPress"):
                    raise RuntimeError("O Claude não deixou mexer no microfone")
                if parar is None:
                    # O botão de parar leva um instante para aparecer
                    self.pid = pid
                    for _ in range(6):
                        time.sleep(0.4)
                        achados = self._botoes(ax, _app_ax(pid)[1])[1]
                        if achados:
                            self.claude = achados[0]
                            break
                return
        if not _vivo(_json(VOZ).get("pid")):
            if subprocess.run(["/usr/bin/pgrep", "-f", ".claude-alerta/app/ClaudeAlerta"], capture_output=True, timeout=5).returncode:
                raise RuntimeError("O Claude Alerta não está aberto no Mac")
        avisar("com.claude-alerta.ditar")


def musica():
    e, n = _json(os.path.join(MUSICA, "estado.json")), _json(os.path.join(MUSICA, "nivel.json")).get("nivel", 1)
    estado = e.get("estado") if _vivo(e.get("pid")) else "fechado"
    return dict(nivel=max(0.0, min(1.0, float(n))), estado=estado or "fechado", mudo=float(n) <= 0)


def musica_volume(nivel):
    os.makedirs(MUSICA, exist_ok=True)
    tmp = os.path.join(MUSICA, "nivel.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"nivel": max(0.0, min(1.0, float(nivel)))}, f)
    os.replace(tmp, os.path.join(MUSICA, "nivel.json"))
    if musica()["estado"] == "fechado":
        if nivel < 0.999:
            musica_abrir()
    else:
        avisar("com.claude-alerta.volume-musica")


def musica_abrir():
    if not os.path.isdir(APP_MUSICA):
        raise RuntimeError("Falta instalar o Volume da Música (music-volume/install.sh)")
    subprocess.run(["/usr/bin/open", "-gj", APP_MUSICA], check=True, timeout=10)


class _Vm(ctypes.Structure):
    _fields_ = ([(n, ctypes.c_uint32) for n in ("livre", "ativa", "inativa", "fixa")]
                + [(f"a{i}", ctypes.c_uint64) for i in range(9)]
                + [(n, ctypes.c_uint32) for n in ("descartavel", "especulativa")]
                + [(f"b{i}", ctypes.c_uint64) for i in range(4)]
                + [(n, ctypes.c_uint32) for n in ("comprimida", "contida", "arquivos", "apps")]
                + [("c0", ctypes.c_uint64)])


_kernel = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
_kernel.mach_host_self.restype = ctypes.c_uint32
_maquina = _kernel.mach_host_self()


def memoria_usada():
    """Bytes em uso pela conta do Monitor de Atividade: apps + fixa + comprimida."""
    v, n = _Vm(), ctypes.c_uint32(ctypes.sizeof(_Vm) // 4)
    erro = _kernel.host_statistics64(ctypes.c_uint32(_maquina), 4, ctypes.byref(v), ctypes.byref(n))
    if erro:
        raise OSError(f"host_statistics64 {erro}")
    return (v.apps - v.descartavel + v.fixa + v.comprimida) * os.sysconf("SC_PAGE_SIZE")
