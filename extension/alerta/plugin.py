"""Claude Alerta no DashHub: pedidos, sessões, uso do plano e tokens por dia, os mesmos dados do app do Mac.

Lê ~/.claude-alerta e ~/.claude, e nada disso sai para a internet. Só a capa da música que o player não
entrega é procurada fora, por título e artista (capa.py). O tablet nunca recebe links nem comandos:
manda só o id do pedido ou da sessão, e o Mac procura o link na própria lista.
"""
import asyncio
import contextlib
import copy
import glob
import json
import os
import re
import subprocess
import sys
import time

from dashhub.api import Plugin, action, control, field

from . import abas, capa, icones, mac

if sys.platform != "darwin":
    raise ImportError("Só para macOS")

CASA = os.path.expanduser("~")
PASTA = os.path.join(CASA, ".claude-alerta")
NUVEM = os.path.join(PASTA, "nuvem")
ALERTA = os.path.join(PASTA, "bin", "alerta")
SESSOES = os.path.join(CASA, ".claude", "sessions")
PROJETOS = os.path.join(CASA, ".claude", "projects")
TITULOS = os.path.join(CASA, "Library", "Application Support", "Claude", "claude-code-sessions")
CHAN, CMSG = r"(chan_[A-Za-z0-9_]{6,120})", r"(cmsg_[A-Za-z0-9_]{6,120})"
H5, SEMANA = 5 * 3600, 7 * 86400


def ler(caminho, padrao=None):
    try:
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return padrao


def vivo(pid):
    try:
        os.kill(int(pid), 0)
        return True
    except PermissionError:
        return True
    except (OSError, TypeError, ValueError):
        return False


def corta(texto, n):
    return texto if len(texto) <= n else texto[:n - 1].rstrip() + "…"


def modelo(m):
    """claude-opus-5-6 -> Opus 5.6"""
    achou = re.match(r"claude-([a-z]+)-(\d+)(?:-(\d{1,2}))?(?!\d)", m)
    return achou[1].capitalize() + " " + achou[2] + ("." + achou[3] if achou[3] else "") if achou else ""


def link_seguro(link):
    return isinstance(link, str) and link.startswith(("claude://", "https://"))


def gravar(caminho, dados):
    tmp = caminho + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)
    os.replace(tmp, caminho)


class Leitor:
    """Toda a leitura de disco. Roda fora do laço do servidor, uma por vez."""

    def __init__(self):
        self.titulos, self.projetos = {}, {}
        self.fundo, self.fundo_lido = set(), 0
        self.tela_desde = {}
        self.conversas_lidas, self.mapa_pronto, self.mapa_lido = {}, [], 0

    def titulo(self, sid):
        if not sid.startswith("local_"):
            return "", False
        guardado = self.titulos.get(sid)
        caminho = guardado[0] if guardado else next(iter(glob.glob(os.path.join(TITULOS, "*", "*", glob.escape(sid) + ".json"))), None)
        if not caminho:
            return "", False
        try:
            mt = os.stat(caminho).st_mtime
        except OSError:
            self.titulos.pop(sid, None)
            return "", False
        if not guardado or guardado[1] != mt:
            j = ler(caminho, {}) or {}
            rc = j.get("remoteControlSpawn") or {}
            guardado = self.titulos[sid] = (caminho, mt, j.get("title") or "", bool(rc.get("projectThreadChild")))
        return guardado[2], guardado[3]

    def projeto(self, sid):
        if sid in self.projetos:
            return self.projetos[sid]
        for caminho in glob.glob(os.path.join(PROJETOS, "*", glob.escape(sid) + ".jsonl")):
            try:
                with open(caminho, "rb") as f:
                    linhas = f.read(1_500_000).decode("utf-8", "ignore").split("\n")[:80]
            except OSError:
                continue

            def achar(padrao, em):
                return next((m.group(1) for m in (re.search(padrao, x) for x in em) if m), "")

            abertura = [x for x in linhas if "<wake reason=" in x and '"prompt_snapshot"' not in x]
            prompt = [x for x in linhas if '"prompt_snapshot"' in x]
            # O endereço que o próprio Claude anota (prompt_snapshot) já traz a conversa. O <wake> nem sempre: na primeira
            # mensagem ele só tem o projeto, e o link abriria o projeto sem a conversa.
            par = next((m for m in (re.search(r"claude\.ai/code/project/" + CHAN + r"\?thread=" + CMSG, x) for x in prompt) if m), None)
            if par:
                proj, th = par.groups()
            else:
                proj = achar(r'<project id=\\*"' + CHAN, abertura) or achar(r"claude\.ai/code/project/" + CHAN, prompt)
                th = achar(r'<thread ts=\\*"' + CMSG, abertura) or achar(r'<message trigger=\\*"true\\*"[^>]*? id=\\*"' + CMSG, abertura)
            pedido = achar(r'<message trigger=\\*"true\\*"[^>]*>(.{1,400}?)(?:<|$)', abertura)
            pedido = re.sub(r"\s+", " ", pedido.replace("\\n", " ").replace('\\"', '"')).strip()
            if proj:
                r = self.projetos[sid] = dict(
                    link="claude://claude.ai/code/project/" + proj + ("?thread=" + th if th else ""),
                    nome=achar(r'Project: \\"([^"\\]{1,120})\\"', linhas),
                    pedido=pedido)
                return r
        return None

    def com_fundo(self):
        # Um `ps` a cada 6 s basta para saber quem tem comando em segundo plano
        if time.time() - self.fundo_lido > 6:
            self.fundo_lido = time.time()
            try:
                saida = subprocess.run(["/bin/ps", "-A", "-o", "ppid=,command="], capture_output=True, timeout=5).stdout
                self.fundo = {int(x.split()[0]) for x in saida.decode("utf-8", "ignore").split("\n")
                              if ".claude/shell-snapshots/snapshot-" in x}
            except (OSError, ValueError, subprocess.SubprocessError):
                self.fundo = set()
        return self.fundo

    def nuvem(self):
        for caminho in glob.glob(os.path.join(NUVEM, "*.json")):
            j = ler(caminho)
            if isinstance(j, dict):
                yield caminho, j

    def pedidos(self):
        agora, r = time.time(), []
        for p in ler(os.path.join(PASTA, "pendencias.json"), []) or []:
            r.append(dict(id=str(p.get("id")), titulo=p.get("titulo") or "", detalhe=p.get("detalhe") or "",
                          tipo=p.get("tipo") or "outro", onde=p.get("sessao") or "", criado=p.get("criado") or 0,
                          origem=p.get("origem") or "manual", link=p.get("link") or "claude://", cli=p.get("sessao_id") or "", fecha=True))
        for _, j in self.nuvem():
            p = j.get("pedido")
            if p and p.get("titulo") and p.get("criado") and (p.get("expira") or agora + 1) > agora:
                r.append(dict(id=f"nuvem-{j.get('chave', '')}-{int(p['criado'])}", titulo=p["titulo"],
                              detalhe=p.get("detalhe") or "", tipo=p.get("tipo") or "decisao",
                              onde=j.get("projeto") or "Nuvem", criado=p["criado"], origem="nuvem",
                              link=j.get("link") or "claude://", fecha=True))
        # Cartões "Permitir" lidos da janela do Claude: só somem quando saem da tela
        tela, vistos = ler(os.path.join(PASTA, "tela.json"), {}) or {}, {}
        if agora - (tela.get("lido") or 0) < 20:
            for c in tela.get("cartoes") or []:
                t, d = c.get("titulo") or "", c.get("detalhe") or ""
                if t:
                    vistos[(t, d)] = desde = self.tela_desde.get((t, d), agora)
                    r.append(dict(id=f"tela-{abs(hash((t, d)))}", titulo=t, detalhe=d, tipo="aprovacao",
                                  onde=c.get("janela") or "Claude", criado=desde, origem="tela", link="claude://", fecha=False))
        self.tela_desde = vistos
        return sorted(r, key=lambda p: -p["criado"])

    def sessoes(self):
        agora, fundo, r = time.time(), self.com_fundo(), []
        for caminho in glob.glob(os.path.join(SESSOES, "*.json")):
            j = ler(caminho)
            if not isinstance(j, dict) or not vivo(j.get("pid")):
                continue
            pasta = os.path.basename((j.get("cwd") or "").rstrip("/"))
            sid = j.get("hostSessionId") or j.get("sessionId") or os.path.basename(caminho)
            titulo, thread = self.titulo(sid)
            cli, do_usuario = j.get("name") or "", j.get("nameSource") == "user" and bool(j.get("name"))
            if titulo and not titulo.startswith("Local session"):
                nome = titulo
            elif do_usuario:
                nome = cli
            else:
                nome = "Thread de projeto" if thread else cli or pasta
            link = "claude://code/continue?session=" + sid if sid.startswith("local_") else "claude://"
            info = self.projeto(j["sessionId"]) if thread and j.get("sessionId") else None
            if info:
                link, pasta = info["link"], info["nome"] or pasta
                if (not titulo or titulo.startswith("Local session")) and not do_usuario and info["pedido"]:
                    nome = corta(info["pedido"], 70)
            ocupada = j.get("status") == "busy"
            r.append(dict(id=sid, cli=j.get("sessionId") or "", nome=nome, onde=pasta, link=link,
                          estado="trabalhando" if ocupada else "fundo" if j.get("pid") in fundo else "parada",
                          desde=(j.get("statusUpdatedAt") or j.get("startedAt") or 0) / 1000))
        for _, j in self.nuvem():
            s = j.get("sessao") or {}
            if s.get("estado") in ("trabalhando", "esperando") and (s.get("ate") or 0) > agora and j.get("chave"):
                r.append(dict(id=j["chave"], cli="", nome=s.get("nome") or "Thread da nuvem",
                              onde=(j.get("projeto") or "Projeto") + " · nuvem", link=j.get("link") or "claude://",
                              estado=s["estado"], desde=s.get("desde") or agora))
        return r

    def uso(self):
        j, agora = ler(os.path.join(PASTA, "uso.json")), time.time()
        if not isinstance(j, dict):
            return None

        def janela(nome, v, dura):
            if not isinstance(v, dict) or v.get("pct") is None:
                return None
            fim = v.get("renova")
            if fim and fim < agora:
                return dict(nome=nome, pct=0, renova=None, dura=dura)
            return dict(nome=nome, pct=max(0, min(100, v["pct"])), renova=fim, dura=dura)

        linhas = [janela("Sessão", j.get("sessao"), H5), janela("Semana", j.get("semana"), SEMANA)]
        linhas += [janela("Semana · " + str(m.get("nome")), m, SEMANA) for m in j.get("modelos") or []]
        return dict(lido=j.get("lido") or 0, linhas=[x for x in linhas if x])

    def tudo(self):
        pedidos, sessoes = self.pedidos(), self.sessoes()
        esperando = {p["link"] for p in pedidos if p["tipo"] != "pronto" and p["link"] != "claude://"}
        for s in sessoes:
            if s["link"] in esperando:
                s["estado"] = "esperando"
        ordem = {"esperando": 0, "trabalhando": 1, "fundo": 2, "parada": 3}
        sessoes.sort(key=lambda s: (ordem[s["estado"]], -s["desde"]))
        return pedidos, sessoes, self.mapa(sessoes), self.uso(), (ler(os.path.join(PASTA, "atividade.json"), {}) or {}).get("dias") or {}

    def _conversa(self, caminho, mt):
        guardada = self.conversas_lidas.get(caminho)
        if not guardada or guardada[0] != mt:
            j = ler(caminho, {}) or {}
            resumo = j.get("postTurnSummary")
            guardada = self.conversas_lidas[caminho] = (mt, dict(
                id=j.get("sessionId") or "", cli=j.get("cliSessionId") or "", titulo=j.get("title") or "",
                pasta=os.path.basename((j.get("originCwd") or j.get("cwd") or "").rstrip("/")) or "Sem pasta",
                visto=(j.get("lastActivityAt") or 0) / 1000, fora=bool(j.get("isArchived")),
                thread=bool((j.get("remoteControlSpawn") or {}).get("projectThreadChild")),
                resumo=corta(str(resumo.get("status_detail") or ""), 220) if isinstance(resumo, dict) else "",
                # Só o que existe vai para o tablet: a lista tem mais de cem conversas
                mais={k: v for k, v in dict(
                    pergunta=isinstance(resumo, dict) and bool(resumo.get("asks_user")),
                    revisar=isinstance(resumo, dict) and resumo.get("status_category") == "review_ready",
                    modelo=modelo(j.get("model") or ""), turnos=j.get("completedTurns") or 0, criado=int((j.get("createdAt") or 0) / 1000),
                    pastas=[os.path.basename(str(x).rstrip("/")) for x in (j.get("writtenRepositories") or [])[:3]]).items() if v}))
        return guardada[1]

    def mapa(self, sessoes):
        """Todas as conversas dos últimos 7 dias, abertas ou não, com o projeto de cada uma. Refeito a cada 10 s."""
        agora = time.time()
        vivas = {s["id"]: s for s in sessoes}
        if agora - self.mapa_lido > 10:
            self.mapa_lido, novas, itens = agora, 0, []
            for caminho in glob.glob(os.path.join(TITULOS, "*", "*", "local_*.json")):
                try:
                    mt = os.stat(caminho).st_mtime
                except OSError:
                    continue
                if agora - mt > SEMANA and caminho not in self.conversas_lidas:
                    continue
                c = self._conversa(caminho, mt)
                if not c["id"] or (c["id"] not in vivas and (c["fora"] or agora - c["visto"] > SEMANA)):
                    continue
                nome, projeto, link, pedido = c["titulo"], c["pasta"], "claude://code/continue?session=" + c["id"], ""
                if c["thread"] and c["cli"]:
                    # Cada conversa de projeto exige abrir o histórico uma vez: poucas por volta, para não travar o disco
                    if c["cli"] not in self.projetos:
                        novas += 1
                    info = self.projeto(c["cli"]) if c["cli"] in self.projetos or novas <= 15 else None
                    if info:
                        projeto, link = info["nome"] or projeto, info["link"]
                        pedido = info["pedido"]
                        if pedido and (not nome or nome.startswith("Local session")):
                            nome = corta(pedido, 70)
                if not nome or nome.startswith("Local session"):
                    nome = "Conversa de projeto" if c["thread"] else "Sem título"
                itens.append(dict(id=c["id"], nome=nome, projeto=projeto, link=link, visto=c["visto"], cli=c["cli"], resumo=c["resumo"],
                                  pedido=corta(pedido, 160) if not nome.startswith(pedido[:40] or "-") else "", **c["mais"]))
            if novas > 15:
                self.mapa_lido = agora - 8
            self.mapa_pronto = itens
        r, conhecidas = [], set()
        for c in self.mapa_pronto:
            conhecidas.add(c["id"])
            s = vivas.get(c["id"])
            r.append(dict(c, estado=s["estado"] if s else "encerrada", visto=max(c["visto"], s["desde"] if s else 0)))
        r += [dict(id=s["id"], nome=s["nome"], projeto=s["onde"].replace(" · nuvem", ""), link=s["link"], cli=s["cli"], visto=s["desde"], resumo="", estado=s["estado"])
              for s in sessoes if s["id"] not in conhecidas]
        # A pasta "loja" e o projeto "Loja" são a mesma coisa no mapa: vale o nome mais usado
        nomes = {}
        for c in r:
            grupo = nomes.setdefault(c["projeto"].casefold(), {})
            grupo[c["projeto"]] = grupo.get(c["projeto"], 0) + 1
        for c in r:
            grupo = nomes[c["projeto"].casefold()]
            c["projeto"] = max(grupo, key=lambda n: (n != n.lower(), grupo[n]))
        return sorted(r, key=lambda c: -c["visto"])

    def fechar_nuvem(self, pid):
        for caminho, j in self.nuvem():
            p = j.get("pedido")
            if p and f"nuvem-{j.get('chave', '')}-{int(p.get('criado') or 0)}" == pid:
                j["pedido"] = None
                gravar(caminho, j)
                return True
        return False


class Alerta(Plugin):
    id = "alerta"
    name = "Claude Alerta"
    description = "Pedidos, sessões, uso do plano e tokens por dia do Claude Alerta deste Mac."
    icon = "sparkle"
    keywords = ["Claude", "Alerta", "sessões", "pedidos"]
    interval = 2
    always = False
    reads = ()

    settings = [
        field("avisar", "Avisar no tablet quando chegar pedido", kind="bool", default=True),
        field("avisar_hook", "Avisar também os pedidos automáticos", kind="bool", default=False,
              help="Permissões e perguntas das sessões locais. Deixe desligado se a extensão Agentes de IA já avisa, para não vir em dobro."),
        field("capas", "Buscar a capa da música quando faltar", kind="bool", default=True,
              help="Procura no iTunes e no Deezer pelo título e artista. Desligar vale depois de reiniciar o SideHub."),
    ]

    widgets = [
        dict(type="alerta.pedidos", may=["alerta.abrir", "alerta.fechar", "alerta.organizar"], label="Precisa de você", icon="bell", w=6, h=6, fields=[]),
        dict(type="alerta.sessoes", may=["alerta.abrir", "alerta.organizar"], label="Sessões do Claude", icon="bot", w=6, h=6, fields=[
            field("paradas", "Mostrar sessões paradas", kind="bool", default=True)]),
        dict(type="alerta.uso", may=["alerta.atualizar_uso", "alerta.organizar"], label="Uso do plano", icon="speed", w=6, h=4, fields=[]),
        dict(type="alerta.mapa", may=["alerta.abrir", "alerta.organizar"], label="Mapa dos projetos", icon="globe", w=16, h=10, fields=[]),
        dict(type="alerta.microfone", may=["alerta.microfone", "alerta.falar", "alerta.organizar"], label="Microfone", icon="mic", w=4, h=2, fields=[]),
        dict(type="alerta.dias", may=["alerta.organizar"], label="Tokens por dia", icon="calendar", w=8, h=4, fields=[]),
    ]

    async def start(self):
        self._nome()
        self._memoria()
        self._disco()
        self.leitor, self.trava = Leitor(), asyncio.Lock()
        self.pedidos, self.sessoes, self.conversas, self.vistos = [], [], [], None
        self.links = {}
        self.mic, self.ax = mac.Microfone(), asyncio.Lock()
        self.mic_visto, self.mudando = dict(onde="", ligado=False, texto=""), ""
        self.vigia = asyncio.create_task(self._vigiar())
        if mac.musica()["nivel"] < 0.999 and mac.musica()["estado"] == "fechado":
            with contextlib.suppress(Exception):
                await asyncio.to_thread(mac.musica_abrir)

    async def stop(self):
        self.vigia.cancel()

    def _sites(self):
        """Nome -> endereço de cada botão que foca uma aba."""
        return dict(sorted({a["nome"]: str(a.get("url") or "") for p in self.host.deck.get("pages") or [] for w in p.get("widgets") or []
                       for a in w.get("actions") or [] if isinstance(a, dict) and a.get("do") == "alerta.aba" and a.get("nome")}.items()))

    async def _olhar(self):
        async with self.ax:
            ativo, mic, musica = await asyncio.to_thread(lambda: (mac.ativo(self._sites()), self.mic.estado(), mac.musica()))
        self.publish(ativo, part="ativo")
        self.mic_visto = mic
        self.publish(dict(mic, mudando=self.mudando), part="mic")
        self.publish(musica, part="musica")

    async def _vigiar(self):
        """App da frente, microfone e volume mudam mais rápido que o resto: uma olhada leve por segundo."""
        while True:
            try:
                await self._olhar()
            except asyncio.CancelledError:
                raise
            except Exception as e:
                print(f"alerta: {e!r}", flush=True)
                await asyncio.sleep(10)
            await asyncio.sleep(1)

    def _nome(self):
        """Nome na tela inicial do tablet, quando o app foi montado como SideHub."""
        web = sys.modules.get("dashhub.web")
        try:
            original = web.app_manifest
            if "<title>SideHub" in (web.WEB / "index.html").read_text(encoding="utf-8") and not hasattr(original, "sidehub"):
                def app_manifest(query):
                    return dict(original(query), name="SideHub", short_name="SideHub")
                app_manifest.sidehub = True
                web.app_manifest = app_manifest
        except Exception as e:
            print(f"alerta: nome: {e!r}", flush=True)

    def _memoria(self):
        """No Mac o DashHub mostra em GB só a memória ativa e a fixa, sem a comprimida: o número não batia com a barra."""
        try:
            sistema = sys.modules[type(self.host.plugins["system"]).__module__]
            original = sistema.memory
            if hasattr(original, "sidehub"):
                return

            def memory():
                _, total, _, troca = original()
                usada = mac.memoria_usada()
                return usada, total, 100 * usada / total, troca
            mac.memoria_usada()
            memory.sidehub = True
            sistema.memory = memory
        except Exception as e:
            print(f"alerta: memória: {e!r}", flush=True)

    def _disco(self):
        """No Mac o DashHub mede só a partição do sistema: um SSD quase cheio aparecia com 12 GB em uso. Aqui vale o disco inteiro, em GB como no Finder."""
        try:
            sistema = sys.modules[type(self.host.plugins["system"]).__module__]
            original = sistema.disks
            if hasattr(original, "sidehub"):
                return

            def disks():
                lista = original()
                for d in lista:
                    if d["system"]:
                        s = os.statvfs("/")
                        total, livre = s.f_blocks * s.f_frsize, s.f_bavail * s.f_frsize
                        d.update(name="SSD", percent=round(100 * (total - livre) / total), used=round((total - livre) / 1e9), total=round(total / 1e9))
                return lista
            disks.sidehub = True
            sistema.disks = disks
        except Exception as e:
            print(f"alerta: disco: {e!r}", flush=True)

    def _capas(self):
        media = self.host.plugins.get("media")
        if media is not None and self.config.get("capas", True):
            try:
                capa.instalar(media, self.http)
            except Exception as e:  # uma versão nova do DashHub não pode derrubar o resto da extensão
                print(f"alerta: capa da música: {e!r}", flush=True)

    async def poll(self):
        self._capas()
        icones.instalar()
        async with self.trava:
            self.pedidos, self.sessoes, self.conversas, uso, dias = await asyncio.to_thread(self.leitor.tudo)
        self._lembrar_links()
        self._avisos_do_dashhub()
        self._avisar()
        self.publish({d: [v.get("tokens") or 0, v.get("respostas") or 0] for d, v in dias.items()}, part="dias")
        self.publish([{k: (int(v) if k == "visto" else v) for k, v in c.items() if k not in ("link", "cli")} for c in self.conversas], part="mapa")
        sem = lambda x, *fora: {k: v for k, v in x.items() if k not in fora}
        return dict(pedidos=[sem(p, "link", "cli") for p in self.pedidos], n=len(self.pedidos),
                    sessoes=[sem(s, "link", "cli") for s in self.sessoes],
                    trabalhando=sum(s["estado"] == "trabalhando" for s in self.sessoes), uso=uso)

    def _lembrar_links(self):
        """Id da conversa, do histórico ou do pedido -> link. Fica mesmo depois que o pedido some: o aviso ainda pode estar na tela do tablet."""
        for x in self.conversas + self.sessoes:
            self.links[x["id"]] = x["link"]
            if x.get("cli"):
                self.links[x["cli"]] = x["link"]
        for p in self.pedidos:
            certo = p["link"] if p["link"] != "claude://" else self.links.get(p.get("cli"), "claude://")
            p["link"] = self.links[p["id"]] = certo
        while len(self.links) > 3000:
            self.links.pop(next(iter(self.links)))

    def _avisos_do_dashhub(self):
        """Os avisos "Claude terminou" são da extensão Agentes, e o toque neles só abria um painel no tablet. Passa a abrir a conversa no Mac."""
        agentes = self.host.plugins.get("agents")
        if agentes is None or getattr(agentes, "_alerta_abre", False):
            return
        original = agentes.notify

        def notify(*a, open=None, approval_id=None, actions=None, **k):
            if open and not approval_id and not actions and open.get("agent") == "claude" and open.get("id"):
                open, actions = None, [{"do": "alerta.abrir", "alvo": str(open["id"])}]
            return original(*a, open=open, approval_id=approval_id, actions=actions, **k)

        agentes.notify, agentes._alerta_abre = notify, True

    def _avisar(self):
        ids = {p["id"] for p in self.pedidos}
        if self.vistos is not None and self.config.get("avisar"):
            for p in self.pedidos:
                if p["id"] not in self.vistos and (p["origem"] != "hook" or self.config.get("avisar_hook")):
                    self.notify(p["titulo"], p["onde"], sticky=p["tipo"] != "pronto",
                                actions=[{"do": "alerta.abrir", "alvo": p["id"]}])
        self.vistos = ids

    def status(self):
        if self.error:
            return "error", self.error
        return None if os.path.exists(ALERTA) else ("warn", "O Claude Alerta não está instalado neste Mac")

    @action("abrir", "Abrir conversa no Mac", icon="external", fields=[field("alvo", "Id do pedido ou da sessão")])
    async def abrir(self, alvo=""):
        # Conversa que acabou de nascer pode não estar na lista ainda
        if alvo not in self.links:
            self.leitor.mapa_lido = 0
            await self.poll()
        link = self.links.get(alvo)
        if not link:
            raise RuntimeError("Não achei essa conversa no Mac")
        if not link_seguro(link):
            raise RuntimeError("O link dessa conversa não pode ser aberto")
        await asyncio.to_thread(subprocess.run, ["/usr/bin/open", link], check=True, timeout=10)

    @action("abrir_claude", "Abrir o Claude no Mac", icon="sparkle", short="Abrir Claude")
    async def abrir_claude(self):
        await asyncio.to_thread(subprocess.run, ["/usr/bin/open", "claude://"], check=True, timeout=10)

    @action("app", "Trazer um app para a frente", icon="app", active="alerta_ativo.{nome|lower}", guess=False, fields=[
        field("path", "Aplicativo", kind="app"),
        field("nome", "Nome que acende o botão", help="Por exemplo claude ou firefox"),
    ])
    async def app(self, path="", nome=""):
        await asyncio.to_thread(mac.abrir_app, path)
        await asyncio.sleep(0.5)
        await self._olhar()

    @action("microfone", "Ligar ou desligar o microfone", icon="mic", active="alerta_mic.ligado", guess=False, short="Microfone")
    async def microfone(self):
        await self._falar(not self.mic_visto["ligado"])

    @action("falar", "Deixar o microfone ligado ou desligado", hidden=True, fields=[field("ligar", "Ligar")])
    async def falar(self, ligar=True):
        await self._falar(str(ligar).lower() in ("true", "1"))

    async def _falar(self, ligar):
        """Um pedido por vez: toque dado enquanto o microfone muda não entra em fila, senão ele ligaria e desligaria sozinho depois."""
        if self.mudando:
            return
        self.mudando = "ligando" if ligar else "parando"
        self.publish(dict(self.mic_visto, mudando=self.mudando), part="mic")
        try:
            async with self.ax:
                await asyncio.to_thread(self.mic.mudar, ligar)
        except abas.SemPermissao:
            raise RuntimeError("Ligue o SideHub em Ajustes do Sistema > Privacidade e Segurança > Acessibilidade") from None
        finally:
            self.mudando = ""
            await self._olhar()

    @control("musica", "Volume da música (só o Firefox)", icon="music", value="alerta_musica.nivel", muted="alerta_musica.mudo")
    async def musica(self, value=1.0):
        await asyncio.to_thread(mac.musica_volume, value)
        self.publish(await asyncio.to_thread(mac.musica), part="musica")

    @action("organizar", "Salvar a posição dos blocos", hidden=True, fields=[field("layout", "Posições")])
    async def organizar(self, layout=""):
        """Só muda lugar, tamanho e página de blocos que já existem: o tablet nunca cria nem altera ações."""
        try:
            pedido = {str(k): [str(v[0]), *(int(n) for n in v[1:5])] for k, v in json.loads(layout).items()}
            if any(len(v) != 5 for v in pedido.values()):
                raise ValueError
        except (ValueError, TypeError, AttributeError, IndexError, KeyError):
            raise RuntimeError("Não entendi as posições dos blocos") from None
        deck = copy.deepcopy(self.host.deck)
        paginas = {p["id"]: p for p in deck["pages"]}
        todos = {w["id"]: (w, p["id"]) for p in deck["pages"] for w in p["widgets"]}
        if not pedido or set(pedido) - set(todos) or {v[0] for v in pedido.values()} - set(paginas):
            raise RuntimeError("A tela mudou no Mac enquanto você organizava: abra de novo")
        for wid, (pagina, x, y, w, h) in pedido.items():
            bloco, antes = todos[wid]
            p = paginas[pagina]
            if x < 0 or y < 0 or w < 1 or h < 1 or x + w > p["cols"] * 2 or y + h > p["rows"] * 2:
                raise RuntimeError("Um dos blocos ficou fora da tela")
            bloco.update(x=x, y=y, w=w, h=h)
            if antes != pagina:
                paginas[antes]["widgets"].remove(bloco)
                p["widgets"].append(bloco)
        for p in paginas.values():
            ocupado = {}
            for b in p["widgets"]:
                if b["id"] not in pedido and not any(v[0] == p["id"] for v in pedido.values()):
                    continue
                for c in ((i, j) for i in range(b["x"], b["x"] + b["w"]) for j in range(b["y"], b["y"] + b["h"])):
                    if c in ocupado:
                        raise RuntimeError("Dois blocos ficaram um em cima do outro")
                    ocupado[c] = b["id"]
        self.host.set_deck(deck)

    @action("aba", "Focar aba do Firefox", icon="globe", active="alerta_ativo.{nome|lower}", guess=False, fields=[
        field("nome", "Nome do site no título da aba", help="Por exemplo WhatsApp ou YouTube Music"),
        field("url", "Endereço, se a aba não estiver aberta"),
    ])
    async def aba(self, nome="", url=""):
        try:
            async with self.ax:
                achou = await asyncio.to_thread(abas.focar, nome, url)
        except abas.SemPermissao:
            raise RuntimeError("Ligue o SideHub em Ajustes do Sistema > Privacidade e Segurança > Acessibilidade") from None
        if not achou:
            if not url.startswith("https://"):
                raise RuntimeError("Essa aba não está aberta no Firefox")
            await asyncio.to_thread(subprocess.run, ["/usr/bin/open", "-b", abas.FIREFOX, url], check=True, timeout=10)
        await asyncio.sleep(0.3)
        await self._olhar()

    @action("fechar", "Fechar um pedido", icon="check", fields=[field("alvo", "Id do pedido")])
    async def fechar(self, alvo=""):
        p = next((x for x in self.pedidos if x["id"] == alvo and x["fecha"]), None)
        if not p:
            raise RuntimeError("Esse pedido já foi fechado")
        if p["origem"] == "nuvem":
            await asyncio.to_thread(self.leitor.fechar_nuvem, alvo)
        else:
            await asyncio.to_thread(subprocess.run, [ALERTA, "fechar", alvo], check=True, capture_output=True, timeout=10)
        self.refresh()

    @action("atualizar_uso", "Atualizar o uso do plano", icon="refresh", short="Atualizar uso")
    async def atualizar_uso(self):
        env = dict(os.environ, ALERTA_USO_FILHO="1")
        env["PATH"] = env.get("PATH", "/usr/bin:/bin") + f":/opt/homebrew/bin:/usr/local/bin:{CASA}/.local/bin"
        await asyncio.to_thread(subprocess.run, [ALERTA, "uso"], env=env, cwd=PASTA, capture_output=True, timeout=90)
        self.refresh()
