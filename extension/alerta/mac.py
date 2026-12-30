"""O que a extensão faz direto no Mac: app da frente, ditado do Claude ou do Claude Alerta e volume do Firefox."""
import ctypes
import functools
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


def _solta(f):
    """Devolve ao macOS o que a consulta usou. Numa thread do Python ninguém faz isso sozinho, e a memória só cresceria."""
    @functools.wraps(f)
    def dentro(*a, **k):
        import objc

        with objc.autorelease_pool():
            return f(*a, **k)
    return dentro


def _andar(ax, raiz, passos, segundos, pagina=False):
    """Os elementos da janela, por camadas. Sempre termina: há janela em que um elemento aponta para ele mesmo.
    Só entra no conteúdo da página com pagina=True."""
    fila, vistos, limite = [raiz] if raiz is not None else [], set(), time.monotonic() + segundos
    while fila and passos > 0 and time.monotonic() < limite:
        el = fila.pop(0)
        if el in vistos:
            continue
        vistos.add(el)
        passos -= 1
        papel = abas._ler(ax, el, "AXRole")
        yield el, papel
        if pagina or papel != "AXWebArea":
            fila += abas._ler(ax, el, "AXChildren") or ()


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


@_solta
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


@_solta
def avisar(nome):
    from Foundation import NSDistributedNotificationCenter

    NSDistributedNotificationCenter.defaultCenter().postNotificationName_object_userInfo_deliverImmediately_(nome, None, None, True)


class Microfone:
    """Um botão só: no Claude usa o ditado do próprio Claude; em qualquer outro app, o do Claude Alerta."""

    @staticmethod
    def _janela(ax, app):
        return abas._ler(ax, app, "AXFocusedWindow") or abas._ler(ax, app, "AXMainWindow")

    def _candidatos(self, ax, app):
        """Os botões com nome de ditado, pela busca do próprio macOS: milissegundos, contra uns 3 s de olhar a janela inteira. None = sem essa busca."""
        achados, buscou = [], False
        for el, papel in _andar(ax, self._janela(ax, app), 300, 0.5):
            if papel != "AXWebArea":
                continue
            for tipo in ("AXButtonSearchKey", "AXCheckBoxSearchKey"):
                for texto in ("dictat", "dita"):
                    erro, lista = ax.AXUIElementCopyParameterizedAttributeValue(el, "AXUIElementsForSearchPredicate", {
                        "AXDirection": "AXDirectionNext", "AXResultsLimit": 30, "AXSearchKey": tipo, "AXSearchText": texto,
                        "AXVisibleOnly": False, "AXImmediateDescendantsOnly": False}, None)
                    buscou = buscou or not erro
                    achados += [x for x in (() if erro else lista or ()) if x not in achados]
        return achados if buscou else None

    def _varrer(self, ax, app):
        return [el for el, papel in _andar(ax, self._janela(ax, app), 20000, 4, True) if papel in ("AXCheckBox", "AXButton")]

    @_solta
    def _botoes(self, ax, app, varrer=False):
        """(ligar, parar) na tela do Claude. Gravando, ele troca o "Dictate" por um "Stop dictation"."""
        achados = self._candidatos(ax, app)
        if achados is None:
            achados = self._varrer(ax, app) if varrer else []
        ligar, parar = [], []
        for el in achados:
            nome = str(abas._ler(ax, el, "AXTitle") or abas._ler(ax, el, "AXDescription") or "")
            if PARAR.match(nome):
                parar.append(el)
            elif LIGAR.match(nome):
                if abas._ler(ax, el, "AXValue") in (1, True):
                    parar.append(el)
                elif abas._ler(ax, el, "AXEnabled") is not False:  # o da outra conversa fica apagado durante um ditado
                    ligar.append(el)
        return ligar, parar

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

    @staticmethod
    def _pid_claude():
        from AppKit import NSRunningApplication

        apps = NSRunningApplication.runningApplicationsWithBundleIdentifier_(CLAUDE) or ()
        return int(apps[0].processIdentifier()) if len(apps) else 0

    def _claude_ligado(self):
        """Vale também o ditado ligado ou parado no próprio Mac."""
        pid = self._pid_claude()
        if not pid:
            return False
        try:
            return bool(self._botoes(*_app_ax(pid))[1])
        except abas.SemPermissao:
            return False

    @_solta
    def estado(self):
        v = _json(VOZ)
        if v.get("fase") == "ditando" and _vivo(v.get("pid")):
            return dict(onde="alerta", ligado=True, texto=str(v.get("texto") or "")[-160:])
        if self._claude_ligado():
            return dict(onde="claude", ligado=True, texto="")
        return dict(onde="", ligado=False, texto="")

    @staticmethod
    def _esperar(pronto, segundos):
        limite = time.monotonic() + segundos
        while not pronto():
            if time.monotonic() > limite:
                return False
            time.sleep(0.1)
        return True

    def _claude(self, pid, ligar):
        ax, app = _app_ax(pid)
        ax.AXUIElementSetAttributeValue(app, "AXManualAccessibility", True)
        feito = lambda: bool(self._botoes(ax, app, True)[1]) == ligar
        for _ in range(2):
            self._esperar(lambda: any(self._botoes(ax, app, True)), 3)
            ligados, parados = self._botoes(ax, app, True)
            if bool(parados) == ligar:
                return
            botoes = ligados if ligar else parados
            if not botoes:
                raise RuntimeError("Não achei o microfone nesta tela do Claude: abra uma conversa")
            if len(botoes) > 1:
                # Tela dividida: o microfone mais perto do campo em que a pessoa está
                foco = self._centro(ax, abas._ler(ax, app, "AXFocusedUIElement"))
                if foco:
                    botoes.sort(key=lambda el: sum((a - b) ** 2 for a, b in zip(self._centro(ax, el) or (1e6, 1e6), foco)))
            erro = ax.AXUIElementPerformAction(botoes[0], "AXPress")
            # O botão pode ter sido trocado pela tela entre achar e apertar (-25202): só aí aperta de novo. Nos outros casos vale o que a tela mostrar
            if erro != -25202:
                break
        if not self._esperar(feito, 4):
            raise RuntimeError("O Claude não ligou o microfone" if ligar else "O Claude não parou o microfone")

    @_solta
    def mudar(self, ligar):
        """Deixa o microfone ligado ou desligado. Já está como pedido: não aperta nada."""
        agora = self.estado()
        if agora["ligado"] == ligar:
            return
        if agora["onde"] == "claude":
            return self._claude(self._pid_claude(), False)
        if ligar:
            bundle, pid = frente()
            if bundle == CLAUDE:
                return self._claude(pid, True)
        if not _vivo(_json(VOZ).get("pid")):
            if subprocess.run(["/usr/bin/pgrep", "-f", ".claude-alerta/app/ClaudeAlerta"], capture_output=True, timeout=5).returncode:
                raise RuntimeError("O Claude Alerta não está aberto no Mac")
        avisar("com.claude-alerta.ditar")
        if not self._esperar(lambda: (_json(VOZ).get("fase") == "ditando") == ligar, 5):
            motivo = str(_json(VOZ).get("status") or "")
            raise RuntimeError(motivo if motivo.startswith(("Sem ", "Nenhum", "Não ")) else "O microfone não respondeu no Mac")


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
