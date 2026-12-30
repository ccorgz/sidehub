const { html, hooks, state, registerWidget, run, Key, Icon, Empty, now } = window.DashHub;

const TIPOS = { decisao: "Decisão", aprovacao: "Aprovação", chave: "Chave", pronto: "Terminou", outro: "Pedido" };
const ESTADOS = { esperando: "esperando você", trabalhando: "trabalhando", fundo: "em segundo plano", parada: "parada" };

function tempo(s) {
  const m = Math.floor((now() - s) / 60);
  if (m < 1) return "agora";
  if (m < 60) return `há ${m} min`;
  if (m < 1440) return `há ${Math.floor(m / 60)} h`;
  const d = Math.floor(m / 1440);
  return d === 1 ? "há 1 dia" : `há ${d} dias`;
}

function renova(s) {
  if (!s) return "conta no próximo uso";
  const d = new Date(s * 1000);
  const hora = d.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
  if (s - now() < 86400) return `renova às ${hora}`;
  return `renova ${d.toLocaleDateString("pt-BR", { weekday: "short" }).replace(".", "")}, ${hora}`;
}

const milhoes = (n) =>
  n >= 1e9 ? `${(n / 1e9).toFixed(1).replace(".", ",")} bi` : n >= 1e6 ? `${(n / 1e6).toFixed(1).replace(".", ",")} mi` : n >= 1e3 ? `${Math.round(n / 1e3)} mil` : `${n}`;

const Parado = () => html`<${Empty} icon="sparkle" title="Claude Alerta desligado" hint="Ligue em Extensões" />`;

function Pedidos({ w }) {
  const s = state.value.alerta;
  if (!s) return html`<${Parado} />`;
  if (!s.pedidos.length) return html`<${Empty} icon="check" title="Nada esperando você" />`;
  return html`<div class="al">
    <header class="al-topo"><span>Precisa de você</span><b>${s.pedidos.length}</b></header>
    <ul class="al-lista">
      ${s.pedidos.map((p) => html`<li key=${p.id} class=${`al-pedido ${p.tipo}`}>
        <${Key} class="al-corpo" label=${`Abrir no Mac: ${p.titulo}`} onPress=${() => run(w, "alerta.abrir", { alvo: p.id })}>
          <span class="al-titulo">${p.titulo}</span>
          ${p.detalhe && html`<span class="al-detalhe">${p.detalhe}</span>`}
          <span class="al-meta">${[TIPOS[p.tipo] || "Pedido", p.onde, tempo(p.criado)].filter(Boolean).join(" · ")}</span>
        <//>
        ${p.fecha && html`<${Key} class="al-x" label=${`Fechar: ${p.titulo}`} onPress=${() => run(w, "alerta.fechar", { alvo: p.id })}><${Icon} name="x" size=${20} /><//>`}
      </li>`)}
    </ul>
  </div>`;
}

function Sessoes({ w }) {
  const s = state.value.alerta;
  if (!s) return html`<${Parado} />`;
  const lista = w.paradas === false ? s.sessoes.filter((x) => x.estado !== "parada") : s.sessoes;
  if (!lista.length) return html`<${Empty} icon="bot" title="Nenhuma sessão ativa" />`;
  return html`<div class="al">
    <header class="al-topo"><span>Sessões</span><b>${s.trabalhando} trabalhando</b></header>
    <ul class="al-lista">
      ${lista.map((x) => html`<li key=${x.id}>
        <${Key} class=${`al-sessao ${x.estado}`} label=${`Abrir no Mac: ${x.nome}`} onPress=${() => run(w, "alerta.abrir", { alvo: x.id })}>
          <i class="al-ponto"></i>
          <span class="al-nome"><span class="al-titulo">${x.nome}</span><span class="al-meta">${x.onde}</span></span>
          <span class="al-estado">${ESTADOS[x.estado]}<br />${tempo(x.desde)}</span>
        <//>
      </li>`)}
    </ul>
  </div>`;
}

function Uso({ w }) {
  const s = state.value.alerta;
  const [lendo, setLendo] = hooks.useState(false);
  if (!s) return html`<${Parado} />`;
  if (!s.uso) return html`<${Empty} icon="speed" title="Sem leitura de uso ainda" />`;
  const atualizar = async () => {
    if (lendo) return;
    setLendo(true);
    try { await run(w, "alerta.atualizar_uso"); } finally { setLendo(false); }
  };
  return html`<${Key} class="al al-uso" label="Atualizar o uso do plano" onPress=${atualizar}>
    <span class="al-topo"><span>Uso do plano</span><b>${lendo ? "lendo…" : tempo(s.uso.lido)}</b></span>
    ${s.uso.linhas.map((l) => {
      const ritmo = l.renova ? Math.max(0, Math.min(100, (1 - (l.renova - now()) / l.dura) * 100)) : null;
      return html`<span key=${l.nome} class="al-janela">
        <span class="al-nome"><span class="al-titulo">${l.nome}</span><span class="al-meta">${renova(l.renova)}</span></span>
        <span class="al-trilho"><i class=${l.pct >= 85 ? "cheio" : ""} style=${`width:${l.pct}%`}></i>${ritmo !== null && html`<u style=${`left:${ritmo}%`}></u>`}</span>
        <b class="al-pct">${Math.round(l.pct)}%</b>
      </span>`;
    })}
  <//>`;
}

const chave = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

const DIA = 86400000;
const CAM = { giro: 0.35, inclina: 0.42, zoom: 1 };
const ALTO = 6.5, LADO = 0.8;
const limita = (v, a, b) => Math.min(b, Math.max(a, v));
const maisDias = (d, n) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
const lembrar = (k, v) => { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch { return null; } };

/* A mesma projeção do app do Mac: ortográfica, encaixada na área, com giro, inclinação e zoom */
function geometria(cam, colunas, W, H) {
  const cg = Math.cos(cam.giro), sg = Math.sin(cam.giro), ci = Math.cos(cam.inclina), si = Math.sin(cam.inclina);
  const fundo = (u, v) => (u - colunas / 2) * sg + (v - 3.5) * cg;
  const cru = (u, v, z) => [(u - colunas / 2) * cg - (v - 3.5) * sg, fundo(u, v) * si - z * ci];
  const xs = [], ys = [];
  for (const u of [0, colunas]) for (const v of [0, 7]) for (const z of [0, ALTO * 0.8]) { const q = cru(u, v, z); xs.push(q[0]); ys.push(q[1]); }
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
  const s = Math.min((W - 8) / Math.max(x1 - x0, 1), (H - 20) / Math.max(y1 - y0, 1)) * cam.zoom;
  const ox = W / 2 - ((x0 + x1) / 2) * s, oy = (H - 12) / 2 - ((y0 + y1) / 2) * s;
  const p = (u, v, z) => { const q = cru(u, v, z); return [ox + q[0] * s, oy + q[1] * s]; };
  const lados = [[0, -1], [1, 0], [0, 1], [-1, 0]]
    .map(([a, b], i) => ({ i, nx: a * cg - b * sg, ny: a * sg + b * cg }))
    .filter((n) => n.ny > 0.001)
    .map((n) => [n.i, 0.62 + 0.12 * n.ny - 0.16 * n.nx]);
  const ordem = Array.from({ length: colunas * 7 }, (_, k) => k)
    .map((k) => [k, fundo(Math.floor(k / 7) + 0.4, (k % 7) + 0.4)]).sort((a, b) => a[1] - b[1]).map((x) => x[0]);
  return { p, lados, ordem };
}

const cantos = (k) => { const u = Math.floor(k / 7), v = k % 7; return [[u, v], [u + LADO, v], [u + LADO, v + LADO], [u, v + LADO]]; };
const altura = (n, maior, sobe) => (n <= 0 || maior <= 0 ? 0.08 : (0.25 + (ALTO - 0.25) * Math.sqrt(n / maior)) * Math.max(0.02, sobe));

/* A cor do tema em RGB, seja qual for o formato em que ela vem */
function corDe(el, nome, reserva) {
  const x = Object.assign(document.createElement("canvas"), { width: 1, height: 1 }).getContext("2d");
  x.fillStyle = reserva;
  x.fillStyle = getComputedStyle(el).getPropertyValue(nome).trim() || reserva;
  x.fillRect(0, 0, 1, 1);
  return [...x.getImageData(0, 0, 1, 1).data].slice(0, 3);
}

function poligono(x, pts) {
  x.beginPath();
  pts.forEach((q, i) => (i ? x.lineTo(q[0], q[1]) : x.moveTo(q[0], q[1])));
  x.closePath();
}

/* O segundo dedo chegou: desfaz a troca de tela que o primeiro tenha começado (por isso o id dele) e prende os dois no desenho */
function soltarTela(el, dedos) {
  el.parentElement.dispatchEvent(new PointerEvent("pointercancel", { bubbles: true, pointerId: dedos.keys().next().value }));
  for (const id of dedos.keys()) try { el.setPointerCapture(id); } catch { /* ponteiro que já saiu */ }
}

function Cidade({ celulas, maior, sel, hoje, cam, escolher, girar }) {
  const tela = hooks.useRef(null);
  const [tam, setTam] = hooks.useState([0, 0]);
  const vivo = hooks.useRef({});
  const dedos = hooks.useRef(new Map());
  const gesto = hooks.useRef(null);
  const colunas = Math.max(2, Math.ceil(celulas.length / 7));

  const desenhar = (sobe) => {
    const el = tela.current, { tam: [W, H], cam: c, celulas: dias, maior: topo, sel: marcado } = vivo.current;
    if (!el || !W || !H) return;
    const dpr = Math.min(2, window.devicePixelRatio || 1), x = el.getContext("2d");
    if (el.width !== Math.round(W * dpr) || el.height !== Math.round(H * dpr)) { el.width = Math.round(W * dpr); el.height = Math.round(H * dpr); }
    x.setTransform(dpr, 0, 0, dpr, 0, 0);
    x.clearRect(0, 0, W, H);
    const g = geometria(c, colunas, W, H);
    const forte = corDe(el, "--accent-hi", "#22c99a"), base = corDe(el, "--tile", "#1a1d21"), texto = corDe(el, "--text", "#ececec");
    const peso = [0, 0.35, 0.55, 0.78, 1];
    const cor = (n, luz) => {
      const b = n ? base.map((v, i) => v + (forte[i] - v) * peso[n]) : base.map((v, i) => v + (texto[i] - v) * 0.12);
      return `rgb(${b.map((v) => Math.round(Math.min(255, v * luz))).join(",")})`;
    };
    const fio = (a) => `rgba(${texto.join(",")},${a})`;
    poligono(x, [g.p(-0.3, -0.3, 0), g.p(colunas + 0.1, -0.3, 0), g.p(colunas + 0.1, 7.1, 0), g.p(-0.3, 7.1, 0)]);
    x.fillStyle = fio(0.03);
    x.fill();
    x.fillStyle = fio(0.6);
    x.font = `11px ${getComputedStyle(el).fontFamily}`;
    x.textAlign = "center";
    x.textBaseline = "middle";
    for (let k = 0; k < colunas - 1; k++) {
      const m = dias[k * 7].d.getMonth();
      if (k ? m !== dias[(k - 1) * 7].d.getMonth() : m === dias[Math.min(3, colunas - 1) * 7].d.getMonth())
        x.fillText(dias[k * 7].d.toLocaleDateString("pt-BR", { month: "short" }).replace(".", ""), ...g.p(k, 7.9, 0));
    }
    for (const k of g.ordem) {
      const dia = dias[k];
      if (!dia) continue;
      const z = altura(dia.n, topo, sobe), q = cantos(k), ativo = dia.k === marcado, brilho = ativo ? 1.25 : 1;
      for (const [i, luz] of g.lados) {
        const a = q[i], b = q[(i + 1) % 4];
        poligono(x, [g.p(a[0], a[1], 0), g.p(b[0], b[1], 0), g.p(b[0], b[1], z), g.p(a[0], a[1], z)]);
        x.fillStyle = cor(dia.nivel, luz * brilho);
        x.fill();
        if (ativo) { x.strokeStyle = fio(0.8); x.lineWidth = 1; x.stroke(); }
      }
      poligono(x, q.map((a) => g.p(a[0], a[1], z)));
      x.fillStyle = cor(dia.nivel, Math.min(1.2, 1.08 * brilho));
      x.fill();
      if (ativo || dia.k === hoje) { x.strokeStyle = fio(ativo ? 0.95 : 0.55); x.lineWidth = ativo ? 1.5 : 1; x.stroke(); }
    }
  };

  vivo.current = { tam, cam, celulas, maior, sel };

  hooks.useEffect(() => {
    const o = new ResizeObserver(([e]) => setTam([e.contentRect.width, e.contentRect.height]));
    o.observe(tela.current.parentElement);
    return () => o.disconnect();
  }, []);

  /* As barras sobem ao entrar no 3D */
  const subiu = hooks.useRef(false);
  hooks.useEffect(() => {
    if (!tam[0] || subiu.current) return;
    subiu.current = true;
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let quadro, t0;
    const passo = (t) => {
      t0 ??= t;
      const f = Math.min(1, (t - t0) / 600);
      desenhar(1 - (1 - f) ** 3);
      if (f < 1) quadro = requestAnimationFrame(passo);
    };
    quadro = requestAnimationFrame(passo);
    return () => { cancelAnimationFrame(quadro); desenhar(1); };
  }, [tam[0] > 0]);

  hooks.useEffect(() => {
    const quadro = requestAnimationFrame(() => desenhar(1));
    return () => cancelAnimationFrame(quadro);
  }, [tam, cam, sel, maior, celulas.length, celulas[celulas.length - 1]?.n]);

  /* O canvas não acompanha o CSS: o tema chega depois da página e a cor de destaque muda aos poucos */
  hooks.useEffect(() => {
    const cores = () => ["--accent-hi", "--tile", "--text"].map((n) => corDe(tela.current, n, "#000")).join();
    let antes = "";
    const relogio = setInterval(() => {
      if (!tela.current || document.hidden) return;
      const agora = cores();
      if (agora !== antes) { antes = agora; desenhar(1); }
    }, 700);
    return () => clearInterval(relogio);
  }, []);

  const noPonto = (px, py) => {
    const g = geometria(cam, colunas, ...tam), x = tela.current.getContext("2d");
    x.save();
    x.setTransform(1, 0, 0, 1, 0, 0);
    let achou = null;
    for (const k of g.ordem.slice().reverse()) {
      if (!celulas[k]) continue;
      const z = altura(celulas[k].n, maior, 1), q = cantos(k);
      const faces = [q.map((a) => g.p(a[0], a[1], z)), ...g.lados.map(([i]) => { const a = q[i], b = q[(i + 1) % 4]; return [g.p(a[0], a[1], 0), g.p(b[0], b[1], 0), g.p(b[0], b[1], z), g.p(a[0], a[1], z)]; })];
      if (faces.some((f) => { poligono(x, f); return x.isPointInPath(px, py); })) { achou = celulas[k].k; break; }
    }
    x.restore();
    return achou;
  };
  const meio = ([a, b]) => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], vao = ([a, b]) => Math.hypot(a[0] - b[0], a[1] - b[1]) || 1;
  const recomeca = () => {
    const v = [...dedos.current.values()];
    gesto.current = v.length ? { dois: true, cam: vivo.current.cam, ...(v.length > 1 && { meio: meio(v), vao: vao(v) }) } : null;
  };
  /* Posição dentro do gráfico mesmo com a tela do editor ou do tablet em escala */
  const ponto = (e) => { const r = tela.current.getBoundingClientRect(); return [((e.clientX - r.left) * tam[0]) / r.width, ((e.clientY - r.top) * tam[1]) / r.height]; };
  /* Igual ao mapa: um dedo é do DashHub (troca de tela) e o toque escolhe o dia; com dois dedos o gráfico gira e dá zoom */
  const desce = (e) => {
    dedos.current.set(e.pointerId, ponto(e));
    if (dedos.current.size === 1) { gesto.current = { de: ponto(e) }; return; }
    e.stopPropagation();
    if (!gesto.current?.dois) soltarTela(tela.current, dedos.current);
    recomeca();
  };
  const move = (e) => {
    const g = gesto.current;
    if (!g || !dedos.current.has(e.pointerId)) return;
    dedos.current.set(e.pointerId, ponto(e));
    if (!g.dois) { const [x, y] = ponto(e); if (Math.hypot(x - g.de[0], y - g.de[1]) > 10) g.mexeu = true; return; }
    e.stopPropagation();
    const v = [...dedos.current.values()];
    if (v.length < 2) return;
    const [x, y] = meio(v);
    girar({ ...g.cam, giro: g.cam.giro + (x - g.meio[0]) * 0.011, inclina: limita(g.cam.inclina + (y - g.meio[1]) * 0.008, 0.12, Math.PI / 2), zoom: limita((g.cam.zoom * vao(v)) / g.vao, 0.6, 3) });
  };
  const sobe = (e) => {
    if (!dedos.current.has(e.pointerId)) return;
    const g = gesto.current;
    dedos.current.delete(e.pointerId);
    if (g?.dois) { e.stopPropagation(); recomeca(); return; }
    gesto.current = null;
    if (e.type === "pointerup" && g && !g.mexeu) escolher(noPonto(...ponto(e)));
  };
  /* No Mac: dois dedos no trackpad giram, pinça dá zoom */
  const roda = (e) => {
    e.preventDefault();
    const c = vivo.current.cam;
    girar(e.ctrlKey ? { ...c, zoom: limita(c.zoom * Math.exp(-e.deltaY * 0.01), 0.6, 3) } : { ...c, giro: c.giro - e.deltaX * 0.005, inclina: limita(c.inclina - e.deltaY * 0.004, 0.12, Math.PI / 2) });
  };
  return html`<div class="al-cidade"><canvas ref=${tela} onPointerDown=${desce} onPointerMove=${move} onPointerUp=${sobe} onPointerCancel=${sobe} onWheel=${roda}></canvas></div>`;
}

function Grade({ celulas, sel, escolher }) {
  const caixa = hooks.useRef(null);
  const [semanas, setSemanas] = hooks.useState(16);
  hooks.useEffect(() => {
    const o = new ResizeObserver(([e]) => {
      const { width, height } = e.contentRect;
      if (height > 0) setSemanas(limita(Math.floor((width + 4) / ((height - 24) / 7 + 4)), 4, 52));
    });
    o.observe(caixa.current);
    return () => o.disconnect();
  }, []);
  const total = Math.ceil(celulas.length / 7), vistas = celulas.slice(Math.max(0, total - semanas) * 7);
  return html`<div class="al-grade" ref=${caixa} style=${`grid-template-columns:repeat(${semanas},minmax(0,1fr))`}>
    ${vistas.map((c) => html`<i key=${c.k} class=${`n${c.nivel}${c.k === sel ? " sel" : ""}`} onClick=${() => escolher(c.k)}></i>`)}
  </div>`;
}

function Dias() {
  const dias = state.value.alerta_dias;
  const [tres, setTres] = hooks.useState(() => lembrar("alerta.dias") !== "2d");
  const [dia, setDia] = hooks.useState(null);
  const [cam, setCam] = hooks.useState(CAM);
  if (!dias) return html`<${Parado} />`;
  const agora = new Date(now() * 1000), hoje = maisDias(agora, 0), kHoje = chave(hoje);
  const soma = (n) => Array.from({ length: n }, (_, i) => (dias[chave(maisDias(hoje, -i))] || [0])[0]).reduce((a, b) => a + b, 0);
  const valores = Object.values(dias).map((v) => v[0]).filter((n) => n > 0).sort((a, b) => a - b);
  const quartis = valores.length ? [0.25, 0.5, 0.75].map((f) => valores[Math.min(valores.length - 1, Math.floor(valores.length * f))]) : [];
  const nivel = (n) => (n > 0 ? 1 + quartis.filter((q) => n > q).length : 0);
  /* 3D: desde uma semana antes do primeiro uso, no máximo 39 semanas. 2D: o que couber na largura */
  const domingo = maisDias(hoje, -hoje.getDay());
  const primeiro = Object.keys(dias).filter((k) => dias[k][0] > 0).sort()[0];
  let inicio = maisDias(domingo, -7 * (tres ? 38 : 51));
  if (tres && primeiro) {
    const antes = maisDias(new Date(`${primeiro}T12:00`), -7), semana = maisDias(antes, -antes.getDay());
    if (semana > inicio) inicio = semana;
  }
  const celulas = [];
  for (let i = 0; i <= Math.round((hoje - inicio) / DIA); i++) {
    const d = maisDias(inicio, i), n = (dias[chave(d)] || [0])[0];
    celulas.push({ k: chave(d), d, n, nivel: nivel(n) });
  }
  const [tokens, respostas] = dias[dia] || [0, 0];
  const media = valores.length ? valores.reduce((a, b) => a + b, 0) / valores.length : 0, vezes = media ? tokens / media : 0;
  const compara = !tokens ? "" : vezes >= 1.05 ? `${vezes.toFixed(1).replace(".", ",")}× a média` : vezes <= 0.95 ? `${Math.round(vezes * 100)}% da média` : "na média";
  const escolher = (k) => setDia((v) => (k === v ? null : k));
  const modo = (m) => { setTres(m); lembrar("alerta.dias", m ? "3d" : "2d"); };
  const numero = (n, nome, cls = "") => {
    const [v, un] = milhoes(n).split(" ");
    return html`<span class=${cls}><b>${v}${un && html`<small>${un}</small>`}</b><em>${nome}</em></span>`;
  };
  return html`<div class="al al-dias">
    <header class="al-topo">
      <div class="al-numeros">${dia
      ? html`<span class="al-dia"><b>${milhoes(tokens)}<small>${compara}</small></b><em>${new Date(`${dia}T12:00`).toLocaleDateString("pt-BR", { weekday: "long", day: "numeric", month: "long" })} · ${respostas} respostas</em></span>`
      : html`${numero(soma(1), "hoje")}${numero(soma(7), "7 dias")}${numero(soma(30), "30 dias")}${numero(valores.reduce((a, b) => a + b, 0), "total", "al-total")}`}</div>
      <span class="al-modos">
        ${tres && cam !== CAM && html`<${Key} class="al-modo" label="Voltar ao ângulo inicial" onPress=${() => setCam(CAM)}><${Icon} name="refresh" size=${16} /><//>`}
        <${Key} class="al-modo al-troca" label=${tres ? "Ver em 2D" : "Ver em 3D"} onPress=${() => modo(!tres)}>${tres ? "2D" : "3D"}<//>
      </span>
    </header>
    ${tres
      ? html`<${Cidade} celulas=${celulas} maior=${valores[valores.length - 1] || 0} sel=${dia} hoje=${kHoje} cam=${cam} escolher=${escolher} girar=${setCam} />`
      : html`<${Grade} celulas=${celulas} sel=${dia || kHoje} escolher=${escolher} />`}
  </div>`;
}

/* ---------- Mapa dos projetos e conversas ---------- */

const JANELAS = [[1, "Hoje"], [3, "3 dias"], [7, "7 dias"]];
const NOMES = { ...ESTADOS, parada: "aberta, parada", encerrada: "não está rodando" };
const PESO = { esperando: 0, trabalhando: 1, fundo: 2, parada: 3, encerrada: 4 };
const POR_PROJETO = 22;
const curto = (t, n) => (t.length > n ? `${t.slice(0, n - 1).trimEnd()}…` : t);

/* O cérebro: um corpo feito de elipsoides fundidos, coberto por linhas que seguem as dobras. x = frente (esquerda) a nuca, y = cima, z = para quem olha */
const PARTES = [[0, 0.05, 0.27, 1, 0.68, 0.4], [0, 0.05, -0.27, 1, 0.68, 0.4], [-0.2, -0.36, 0.4, 0.52, 0.25, 0.25], [-0.2, -0.36, -0.4, 0.52, 0.25, 0.25], [0.6, -0.5, 0, 0.36, 0.24, 0.46], [0.33, -0.72, 0, 0.13, 0.4, 0.14]];
/* Onde cada projeto mora, do que tem mais conversas ao que tem menos */
const REGIOES = [[-0.05, 0.27], [-0.64, 0.12], [0.66, 0.1], [-0.3, -0.36], [0.62, -0.5], [0.28, -0.14], [-0.42, 0.55], [0.36, 0.56], [-0.86, -0.16], [-0.28, -0.04]];
const TINTAS = [[52, 211, 153], [56, 189, 248], [167, 139, 250], [251, 113, 133], [190, 242, 100], [45, 212, 191], [244, 114, 182], [129, 140, 248], [125, 211, 252], [216, 180, 254]];
const AMBAR = [251, 191, 36], NEUTRA = [120, 150, 140];
const corpo = (x, y, z) => {
  let s = 0;
  for (const [a, b, c, p, q, r] of PARTES) s += Math.exp(-14 * (Math.hypot((x - a) / p, (y - b) / q, (z - c) / r) - 1) * Math.min(p, q, r));
  return -Math.log(s) / 14;
};
const dobra = (x, y, z) => {
  /* No cerebelo as linhas são finas e deitadas; no resto, sinuosas */
  if (y < -0.3 && x > 0.28) return y * 9 + 0.25 * Math.sin(x * 7);
  const a = x + 0.22 * Math.sin(y * 5.2 + z * 3), b = y + 0.2 * Math.sin(x * 6.1 - z * 2.3), c = z + 0.18 * Math.sin(x * 4.3 + y * 4.9);
  return Math.sin(a * 8.6 + 1.5 * Math.sin(b * 6.1)) + Math.sin(b * 9.2 + 1.3 * Math.sin(c * 6.6 + a * 2.4)) + 0.5 * Math.sin(c * 9.4 + a * 3.7);
};
const inclina = (f, [x, y, z], e = 0.004) => [(f(x + e, y, z) - f(x - e, y, z)) / (2 * e), (f(x, y + e, z) - f(x, y - e, z)) / (2 * e), (f(x, y, z + e) - f(x, y, z - e)) / (2 * e)];
const unir = (v) => { const d = Math.hypot(...v) || 1; return [v[0] / d, v[1] / d, v[2] / d]; };
const pousar = (p) => {
  for (let i = 0; i < 4; i++) { const f = corpo(...p), g = inclina(corpo, p), d = g[0] ** 2 + g[1] ** 2 + g[2] ** 2 || 1, k = limita(f / d, -0.2, 0.2); p = [p[0] - g[0] * k, p[1] - g[1] * k, p[2] - g[2] * k]; }
  return p;
};
/* A pele do lado de quem olha, na altura (x, y); fora do contorno, puxa para o centro da região */
const naPele = (x, y, cx = 0, cy = 0) => {
  for (let i = 0; i < 14; i++) {
    for (let z = 0.8; z > 0; z -= 0.02) if (corpo(x, y, z) < 0) { const p = pousar([x, y, z]); return { p, n: unir(inclina(corpo, p)) }; }
    x += (cx - x) * 0.12; y += (cy - y) * 0.12;
  }
  return { p: [x, y, 0], n: [0, 0, 1] };
};
let linhas = null;
function tecer() {
  if (linhas) return linhas;
  linhas = [];
  const casas = new Map(), LADO = 0.04, casa = (p) => p.map((v) => Math.floor(v / LADO)).join();
  const livre = (p, meu, folga) => {
    const [a, b, c] = p.map((v) => Math.floor(v / LADO));
    for (let i = a - 1; i <= a + 1; i++) for (let j = b - 1; j <= b + 1; j++) for (let k = c - 1; k <= c + 1; k++)
      for (const q of casas.get(`${i},${j},${k}`) || []) if (q.dono !== meu && Math.hypot(q.p[0] - p[0], q.p[1] - p[1], q.p[2] - p[2]) < folga) return false;
    return true;
  };
  const N = 2600;
  for (let i = 0; i < N; i++) {
    const s = PARTES[(i * 7) % 6], h = 1 - (2 * (i + 0.5)) / N, r = Math.sqrt(1 - h * h), a = i * 2.39996;
    const inicio = pousar([s[0] + s[3] * r * Math.cos(a), s[1] + s[4] * h, s[2] + s[5] * r * Math.sin(a)]);
    if (Math.abs(corpo(...inicio)) > 0.02 || !livre(inicio, -1, 0.036)) continue;
    const lados = [1, -1].map((sentido) => {
      const pontos = [];
      let p = inicio;
      for (let k = 0; k < 24; k++) {
        const g = inclina(corpo, p), d = inclina(dobra, p), v = unir([g[1] * d[2] - g[2] * d[1], g[2] * d[0] - g[0] * d[2], g[0] * d[1] - g[1] * d[0]]);
        p = pousar([p[0] + v[0] * 0.026 * sentido, p[1] + v[1] * 0.026 * sentido, p[2] + v[2] * 0.026 * sentido]);
        if (!livre(p, i, 0.027)) break;
        pontos.push(p);
      }
      return pontos;
    });
    const pontos = [...lados[1].reverse(), inicio, ...lados[0]];
    if (pontos.length < 9) continue;
    for (const p of pontos) { const c = casa(p); if (!casas.has(c)) casas.set(c, []); casas.get(c).push({ p, dono: i }); }
    let liso = pontos;
    for (let v = 0; v < 2; v++) liso = liso.map((p, k) => (k && k < liso.length - 1 ? p.map((c, j) => (liso[k - 1][j] + 2 * c + liso[k + 1][j]) / 4) : p));
    liso = liso.filter((_, k) => k % 2 === 0 || k === liso.length - 1);
    linhas.push({ pts: liso, ns: liso.map((p) => unir(inclina(corpo, p))), meio: liso[liso.length >> 1], semente: (i * 0.618) % 1 });
  }
  return linhas;
}

const brilhos = new Map();
function brilho(cor) {
  const chave = cor.join();
  if (!brilhos.has(chave)) {
    const c = document.createElement("canvas"), x = c.getContext("2d");
    c.width = c.height = 128;
    const g = x.createRadialGradient(64, 64, 0, 64, 64, 64);
    for (const [p, a] of [[0, 1], [0.12, 0.62], [0.3, 0.24], [0.6, 0.06], [1, 0]]) g.addColorStop(p, `rgba(${chave},${a})`);
    x.fillStyle = g; x.fillRect(0, 0, 128, 128);
    brilhos.set(chave, c);
  }
  return brilhos.get(chave);
}

function agrupar(lista, dias) {
  const limite = now() - dias * 86400, por = new Map();
  for (const c of lista) { if (!por.has(c.projeto)) por.set(c.projeto, []); por.get(c.projeto).push(c); }
  /* Cada projeto fica com a mesma região e cor para sempre. Quem chega pega a melhor livre, e a região só é liberada quando ele passa uma semana sumido e falta lugar */
  let casa = {};
  try { casa = JSON.parse(lembrar("alerta.regioes")) || {}; } catch { /* primeira vez */ }
  const antes = JSON.stringify(casa);
  for (const nome of [...por.keys()].sort((a, b) => por.get(b).length - por.get(a).length || a.localeCompare(b))) {
    if (casa[nome] !== undefined) continue;
    const usadas = new Set(Object.values(casa));
    let i = REGIOES.findIndex((_, k) => !usadas.has(k));
    if (i < 0) { const velho = Object.keys(casa).find((n) => !por.has(n)); if (velho) { i = casa[velho]; delete casa[velho]; } }
    if (i >= 0) casa[nome] = i;
  }
  if (JSON.stringify(casa) !== antes && lista.length) lembrar("alerta.regioes", JSON.stringify(casa));
  return [...por].sort((a, b) => a[0].localeCompare(b[0])).map(([nome, semana]) => {
    const i = casa[nome] ?? REGIOES.length;
    const todos = semana.filter((c) => c.estado !== "encerrada" || c.visto >= limite).sort((a, b) => PESO[a.estado] - PESO[b.estado] || b.visto - a.visto);
    const conta = (e) => todos.filter((c) => c.estado === e).length;
    return { nome, i, cor: TINTAS[i % TINTAS.length], todos, itens: todos.slice(0, POR_PROJETO), trabalhando: conta("trabalhando"), esperando: conta("esperando"), fundo: conta("fundo") };
  }).filter((p) => p.todos.length && p.i < REGIOES.length);
}

const resumir = (p) => [p.esperando && `${p.esperando} esperando você`, p.trabalhando && `${p.trabalhando} trabalhando`, p.fundo && `${p.fundo} ao fundo`].filter(Boolean).join(" · ") || "nada rodando";
const conversas = (n) => `${n} ${n === 1 ? "conversa" : "conversas"}`;

const GRUPOS = [["esperando", "Esperando você"], ["trabalhando", "Trabalhando agora"], ["fundo", "Em segundo plano"], ["parada", "Abertas, paradas"], ["encerrada", "Sem rodar"]];
const SELOS = { esperando: "Esperando você", trabalhando: "Trabalhando", fundo: "Em segundo plano", parada: "Parada", encerrada: "Encerrada" };

function Cartao({ w, c, aberta, escolher }) {
  const li = hooks.useRef(null);
  hooks.useEffect(() => { if (aberta) li.current?.scrollIntoView({ block: "nearest", behavior: "smooth" }); }, [aberta]);
  const texto = c.resumo || c.pedido, dados = [c.modelo, c.turnos && `${c.turnos} ${c.turnos === 1 ? "resposta" : "respostas"}`, ...(c.pastas || [])].filter(Boolean);
  return html`<li ref=${li} class=${`al-cartao ${c.estado}${aberta ? " on" : ""}`}>
    <${Key} class="al-cartao-corpo" label=${`${c.nome}, ${SELOS[c.estado]}`} onPress=${() => escolher(aberta ? null : c.id)}>
      <span class="al-cartao-linha"><span class="al-selo"><i></i>${SELOS[c.estado]}</span>${c.estado !== "esperando" && (c.pergunta ? html`<span class="al-selo pergunta">Fez uma pergunta</span>` : c.revisar && html`<span class="al-selo revisar">Pronta para revisar</span>`)}<time>${tempo(c.visto)}</time></span>
      <span class="al-titulo">${c.nome}</span>
      ${texto && html`<span class="al-detalhe">${texto}</span>`}
      ${dados.length > 0 && html`<span class="al-dados">${dados.map((d) => html`<span key=${d}>${d}</span>`)}</span>`}
    <//>
    ${aberta && html`<div class="al-cartao-pe">
      ${c.resumo && c.pedido && html`<p><b>Pedido</b>${c.pedido}</p>`}
      ${c.criado && html`<p><b>Começou</b>${tempo(c.criado)}</p>`}
      <${Key} class="al-botao" label=${`Abrir no Mac: ${c.nome}`} onPress=${() => run(w, "alerta.abrir", { alvo: c.id })}><${Icon} name="external" size=${17} /><span>Abrir no Mac</span><//>
    </div>`}
  </li>`;
}

function Painel({ w, p, escolhida, escolher, fechar }) {
  const n = (e) => p.todos.filter((c) => c.estado === e).length;
  return html`<aside class="al-painel" style=${{ "--cor": `rgb(${p.cor.join(",")})` }}>
    <header class="al-painel-topo"><i></i><b>${p.nome}</b><${Key} class="al-fechar" label="Voltar ao mapa" onPress=${fechar}><${Icon} name="x" size=${20} /><//></header>
    <div class="al-painel-numeros">${[[n("trabalhando") + n("fundo"), "rodando", "t"], [n("esperando"), "esperando você", "e"], [p.todos.length, p.todos.length === 1 ? "conversa" : "conversas", ""]].map(([v, nome, cls]) => html`<span key=${nome}><b class=${v ? cls : ""}>${v}</b>${nome}</span>`)}</div>
    <div class="al-rolo">${GRUPOS.map(([e, nome]) => { const l = p.todos.filter((c) => c.estado === e); return l.length > 0 && html`<section key=${e}><h3>${nome}<span>${l.length}</span></h3><ul>${l.map((c) => html`<${Cartao} key=${c.id} w=${w} c=${c} aberta=${c.id === escolhida} escolher=${escolher} />`)}</ul></section>`; })}</div>
  </aside>`;
}

function Mapa({ w }) {
  const lista = state.value.alerta_mapa;
  const tela = hooks.useRef(null), caixa = hooks.useRef(null), dedos = hooks.useRef(new Map()), gesto = hooks.useRef(null);
  const vagas = hooks.useRef(new Map()), vivo = hooks.useRef({}), quadro = hooks.useRef({ nos: [], raizes: [] });
  const cam = hooks.useRef({ x: 0, y: -0.1, z: 1, giro: 0, tomba: 0.08, dx: 0 }), mao = hooks.useRef({ x: 0, y: 0, z: 1 });
  const [tam, setTam] = hooks.useState([0, 0]);
  const [dias, setDias] = hooks.useState(() => Number(lembrar("alerta.mapa")) || 1);
  const [projeto, setProjeto] = hooks.useState(null);
  const [conversa, setConversa] = hooks.useState(null);
  const [solto, setSolto] = hooks.useState(false);
  const projetos = hooks.useMemo(() => agrupar(lista || [], dias), [lista, dias]);

  /* Cada conversa guarda a vaga dela na região enquanto existir. O galho sai do neurônio mais perto, já ligado ao projeto */
  const redes = hooks.useMemo(() => projetos.map((p) => {
    const [cx, cy] = REGIOES[p.i], raiz = naPele(cx, cy);
    const minhas = vagas.current.get(p.nome) || new Map(), ids = new Set(p.itens.map((c) => c.id));
    for (const id of minhas.keys()) if (!ids.has(id)) minhas.delete(id);
    const usadas = new Set(minhas.values());
    let livre = 1;
    for (const c of p.itens) if (!minhas.has(c.id)) { while (usadas.has(livre)) livre++; usadas.add(livre); minhas.set(c.id, livre); }
    vagas.current.set(p.nome, minhas);
    const nos = p.itens.map((c) => {
      const v = minhas.get(c.id), r = 0.05 + 0.074 * Math.sqrt(v), a = v * 2.39996 + p.i;
      return { c, r, ...naPele(cx + r * Math.cos(a), cy + r * 0.92 * Math.sin(a), cx, cy) };
    }).sort((a, b) => a.r - b.r);
    nos.forEach((n, i) => {
      n.pai = raiz;
      let perto = Math.hypot(n.p[0] - raiz.p[0], n.p[1] - raiz.p[1]) * 0.8;
      for (const q of nos.slice(0, i)) { const d = Math.hypot(n.p[0] - q.p[0], n.p[1] - q.p[1]); if (d < perto) { perto = d; n.pai = q; } }
    });
    return { p, raiz, nos, alcance: 0.2 + 0.074 * Math.sqrt(p.itens.length) };
  }), [projetos]);
  /* De quem é cada dobra */
  const donos = hooks.useMemo(() => lista && tecer().map((l) => {
    let dono = -1, perto = 1;
    redes.forEach((r, i) => { const d = Math.hypot(l.meio[0] - r.raiz.p[0], l.meio[1] - r.raiz.p[1], (l.meio[2] - r.raiz.p[2]) * 0.8) / (r.alcance + 0.1); if (d < perto) { perto = d; dono = i; } });
    return dono;
  }), [redes]);

  const [W, H] = tam, largo = W > 760, escala = Math.min(W * (largo ? 0.29 : 0.44), H * 0.5);
  /* Os nomes ficam dos lados, como num atlas, cada um na altura da sua região */
  const placas = hooks.useMemo(() => {
    if (!largo) return [];
    const x = redes.map((r, i) => ({ i, x: r.raiz.p[0], y: H / 2 - (r.raiz.p[1] + 0.1) * escala })).sort((a, b) => a.x - b.x), n = x.length, meio = limita(x.filter((o) => o.x < 0.1).length, n - 5, 5);
    return [x.slice(0, meio), x.slice(meio)].flatMap((lado, k) => {
      lado.sort((a, b) => a.y - b.y);
      const vao = Math.min(118, (H - 130) / Math.max(1, lado.length));
      let y = 92;
      for (const o of lado) { o.y = Math.max(o.y - 26, y); y = o.y + vao; }
      const sobra = y - vao + 70 - H;
      if (sobra > 0) for (const o of lado) o.y -= sobra;
      for (let j = lado.length - 2; j >= 0; j--) lado[j].y = Math.min(lado[j].y, lado[j + 1].y - vao);
      return lado.map((o) => ({ ...o, direita: k === 1 }));
    });
  }, [redes, W, H]);
  vivo.current = { W, H, escala, largo, redes, donos, placas, projeto, conversa, solto };

  hooks.useEffect(() => {
    if (!caixa.current) return;
    const o = new ResizeObserver(([e]) => setTam([e.contentRect.width, e.contentRect.height]));
    o.observe(caixa.current);
    return () => o.disconnect();
  }, [!lista]);

  const desenhar = (t, dt, calmo) => {
    const el = tela.current, { W, H, escala, largo, redes, donos, placas, projeto, conversa, solto } = vivo.current;
    if (!el || !W || !H || !donos) return;
    const dpr = Math.min(1.35, window.devicePixelRatio || 1), x = el.getContext("2d");
    if (el.width !== Math.round(W * dpr) || el.height !== Math.round(H * dpr)) { el.width = Math.round(W * dpr); el.height = Math.round(H * dpr); }
    const foco = redes.findIndex((r) => r.p.nome === projeto), raiz = foco >= 0 ? redes[foco].raiz.p : null, m = mao.current, c = cam.current;
    const ir = raiz ? { x: raiz[0], y: raiz[1], z: 1.9, giro: -raiz[0] * 0.3, tomba: 0.04, dx: largo ? -210 : 0 } : { x: 0, y: -0.1, z: 1, giro: 0, tomba: 0.08, dx: 0 };
    const f = calmo ? 1 : 1 - Math.exp(-dt / 260);
    for (const k in ir) c[k] += (ir[k] - c[k]) * f;
    const balanco = raiz ? 0.35 : 1, giro = c.giro + 0.3 * balanco * Math.sin(t / 6500), tomba = c.tomba + 0.05 * balanco * Math.sin(t / 4700);
    const cg = Math.cos(giro), sg = Math.sin(giro), ct = Math.cos(tomba), st = Math.sin(tomba), S = escala * c.z * m.z, ox = W / 2 + c.dx + m.x, oy = H / 2 + m.y;
    const vira = (a, b, d) => { const X = a * cg + d * sg, Z = d * cg - a * sg; return [X, b * ct - Z * st, Z * ct + b * st]; };
    const eixo = vira(c.x, c.y, raiz ? raiz[2] : 0);
    const P = (p, sobe = 0, n) => { const v = n ? vira(p[0] + n[0] * sobe, p[1] + n[1] * sobe, p[2] + n[2] * sobe) : vira(p[0], p[1], p[2]), e = 3.6 / (3.6 - v[2]); return [ox + (v[0] - eixo[0]) * S * e, oy - (v[1] - eixo[1]) * S * e, v[2]]; };
    const frente = (n) => (n[2] * cg - n[0] * sg) * ct + n[1] * st;
    const cor = (k, a) => `rgba(${k[0]},${k[1]},${k[2]},${a})`;
    x.setTransform(dpr, 0, 0, dpr, 0, 0);
    x.clearRect(0, 0, W, H);
    x.globalCompositeOperation = "lighter"; x.lineCap = "round"; x.lineJoin = "round";
    const luz = (k, px, py, r, a) => { x.globalAlpha = a; x.drawImage(brilho(k), px - r, py - r, r * 2, r * 2); x.globalAlpha = 1; };
    const apagado = (i) => (foco >= 0 && foco !== i ? 0.22 : 1);

    /* A névoa de cada região */
    const [nx, ny] = P([0, 0, 0]);
    luz([24, 120, 88], nx, ny, S * 1.5, 0.2);
    redes.forEach((r, i) => {
      const [px, py] = P(r.raiz.p), ativo = r.p.trabalhando || r.p.esperando;
      luz(r.p.cor, px, py, S * (r.alcance + 0.25), (ativo ? 0.42 + 0.08 * Math.sin(t / 900 + i) : 0.2) * apagado(i));
    });

    /* As dobras: atrás quase somem, na borda acendem, como vidro */
    const feixes = new Map(), L = tecer(), faiscas = [];
    L.forEach((l, i) => {
      const dono = donos[i], n = l.pts.length;
      let ax = 0, ay = 0, mx = 0, my = 0, faixa = 0, faixaAntes = -1, feixe = null;
      for (let k = 0; k < n; k++) {
        const p = l.pts[k], m = l.ns[k], nz = (m[2] * cg - m[0] * sg) * ct + m[1] * st;
        const X = p[0] * cg + p[2] * sg, Z = p[2] * cg - p[0] * sg, e = 3.6 / (3.6 - Z * ct - p[1] * st), qx = ox + (X - eixo[0]) * S * e, qy = oy - (p[1] * ct - Z * st - eixo[1]) * S * e;
        faixa = nz < -0.05 ? 0 : nz < 0.38 ? 2 : 1;
        if (k) {
          const nx = (ax + qx) / 2, ny = (ay + qy) / 2;
          if (faixa !== faixaAntes) {
            const chave = dono * 3 + faixa + 3;
            feixe = feixes.get(chave);
            if (!feixe) feixes.set(chave, (feixe = { d: new Path2D(), dono, faixa }));
            feixe.d.moveTo(k > 1 ? mx : ax, k > 1 ? my : ay);
            faixaAntes = faixa;
          }
          feixe.d.quadraticCurveTo(ax, ay, nx, ny);
          mx = nx; my = ny;
        }
        ax = qx; ay = qy;
      }
      const r = redes[dono];
      if (!calmo && r?.p.trabalhando && l.semente < 0.4) {
        const fase = ((t / 2600 + l.semente * 9) % 2.4) * l.pts.length, k = Math.floor(fase);
        if (k < l.pts.length - 1 && frente(l.ns[k]) > 0) faiscas.push([l, k, fase - k, r.p.cor, apagado(dono)]);
      }
    });
    for (const { d, dono, faixa } of feixes.values()) {
      const r = redes[dono], ativo = r && (r.p.trabalhando || r.p.esperando);
      x.strokeStyle = cor(r ? r.p.cor : NEUTRA, [0.05, r ? (ativo ? 0.34 : 0.24) : 0.15, r ? 0.55 : 0.32][faixa] * (r ? apagado(dono) : foco >= 0 ? 0.4 : 1));
      x.lineWidth = (faixa ? 1.25 : 1) * Math.min(1.5, c.z);
      x.stroke(d);
    }
    for (const [l, k, resto, tinta, a] of faiscas) {
      x.beginPath();
      for (let j = Math.max(0, k - 4); j <= k + 1; j++) { const q = P(l.pts[j]); const v = j <= k ? P(l.pts[j + 1]) : q, mx = (q[0] + v[0]) / 2, my = (q[1] + v[1]) / 2; j === Math.max(0, k - 4) ? x.moveTo(mx, my) : x.quadraticCurveTo(q[0], q[1], mx, my); }
      x.strokeStyle = cor(tinta, 0.75 * a); x.lineWidth = 2; x.stroke();
      const A = P(l.pts[k]), B = P(l.pts[k + 1]);
      luz([230, 255, 245], A[0] + (B[0] - A[0]) * resto, A[1] + (B[1] - A[1]) * resto, 9, 0.85 * a);
    }

    /* Os neurônios e seus galhos */
    const toque = [], raizes = [], nomes = [], z = Math.min(1.5, c.z * m.z);
    redes.forEach((r, i) => {
      const a = apagado(i), [px, py] = P(r.raiz.p, 0.05, r.raiz.n);
      raizes.push({ nome: r.p.nome, x: px, y: py, r: r.alcance * S });
      for (const n of r.nos) {
        const q = (n.tela = P(n.p, 0.04, n.n)), o = n.pai === r.raiz ? [px, py] : n.pai.tela || P(n.pai.p, 0.04, n.pai.n), e = n.c.estado, vivoAgora = e === "trabalhando" || e === "esperando", tinta = e === "esperando" ? AMBAR : r.p.cor;
        const mx = (q[0] + o[0]) / 2 - (q[1] - o[1]) * 0.18, my = (q[1] + o[1]) / 2 + (q[0] - o[0]) * 0.18;
        const g = x.createLinearGradient(o[0], o[1], q[0], q[1]);
        g.addColorStop(0, cor(tinta, (vivoAgora ? 0.95 : 0.6) * a)); g.addColorStop(1, cor(tinta, (vivoAgora ? 0.8 : 0.22) * a));
        x.strokeStyle = g; x.lineWidth = (vivoAgora ? 2.2 : 1.3) * z;
        x.beginPath(); x.moveTo(o[0], o[1]); x.quadraticCurveTo(mx, my, q[0], q[1]); x.stroke();
        if (vivoAgora && !calmo) { const s = (t / 1300 + n.r * 5) % 1, u = 1 - s; luz([235, 255, 248], u * u * o[0] + 2 * u * s * mx + s * s * q[0], u * u * o[1] + 2 * u * s * my + s * s * q[1], 10 * z, 0.9 * a); }
      }
      for (const n of r.nos) {
        const [qx, qy] = n.tela, e = n.c.estado, pulso = calmo ? 0.5 : (Math.sin(t / 480 + n.r * 40) + 1) / 2, eleito = n.c.id === conversa;
        toque.push({ id: n.c.id, projeto: r.p.nome, x: qx, y: qy });
        const tinta = e === "esperando" ? AMBAR : r.p.cor, vivoAgora = e === "trabalhando" || e === "esperando";
        if (vivoAgora) luz(tinta, qx, qy, (24 + pulso * 9) * z, 0.9 * a); else luz(tinta, qx, qy, (e === "encerrada" ? 9 : 15) * z, (e === "encerrada" ? 0.55 : 0.85) * a);
        x.beginPath(); x.arc(qx, qy, (vivoAgora ? 4.6 : e === "encerrada" ? 2.2 : 3.4) * z, 0, 7);
        if (e === "fundo") { x.strokeStyle = cor(r.p.cor, a); x.lineWidth = 1.8; x.stroke(); } else { x.fillStyle = vivoAgora ? cor([240, 255, 250], a) : cor(tinta, (e === "parada" ? 0.95 : 0.6) * a); x.fill(); }
        if (eleito) { x.beginPath(); x.arc(qx, qy, 13 * z, 0, 7); x.strokeStyle = "rgba(255,255,255,.9)"; x.lineWidth = 1.6; x.stroke(); }
        if (foco === i || (foco < 0 && vivoAgora)) nomes.push({ x: qx, y: qy, t: curto(n.c.nome, foco === i ? 30 : 24), o: eleito ? -1 : PESO[e], f: vivoAgora || eleito, lado: qx >= px ? 1 : -1 });
      }
      luz(r.p.cor, px, py, 34 * z, a); luz([235, 255, 248], px, py, 15 * z, a);
      x.beginPath(); x.arc(px, py, 5 * z, 0, 7); x.fillStyle = cor([245, 255, 251], a); x.fill();
    });
    quadro.current = { nos: toque, raizes };

    x.globalCompositeOperation = "source-over";
    if (foco < 0 && !solto) for (const pl of placas) {
      const r = redes[pl.i], q = raizes[pl.i];
      if (!q) continue;
      const lx = pl.direita ? W - 236 : 236, ly = pl.y + 13, g = x.createLinearGradient(lx, ly, q.x, q.y);
      g.addColorStop(0, cor(r.p.cor, 0.75)); g.addColorStop(1, cor(r.p.cor, 0.12));
      x.strokeStyle = g; x.lineWidth = 1; x.beginPath(); x.moveTo(lx, ly); x.lineTo(lx + (pl.direita ? -26 : 26), ly); x.lineTo(q.x, q.y); x.stroke();
    }
    const fonte = getComputedStyle(el).fontFamily, postos = raizes.filter((_, i) => foco < 0 || foco === i).map((q) => [q.x - 12, q.y - 12, q.x + 12, q.y + 12]);
    if ((!largo || solto) && foco < 0) for (const [i, q] of raizes.entries()) nomes.push({ x: q.x, y: q.y, t: redes[i].p.nome, o: -2, f: true, lado: 1 });
    for (const o of nomes.sort((a, b) => a.o - b.o)) {
      x.font = `${o.f ? 600 : 500} 13px ${fonte}`;
      const l = x.measureText(o.t).width, beira = foco < 0 && largo && !solto ? 250 : 8;
      if (o.lado > 0 && o.x + 15 + l > W - (foco >= 0 && largo ? 456 : beira)) o.lado = -1; else if (o.lado < 0 && o.x - 15 - l < beira) o.lado = 1;
      const x0 = o.lado > 0 ? o.x + 15 : o.x - 15 - l, q = [x0 - 6, o.y - 11, x0 + l + 6, o.y + 11];
      if (o.o > -1 && postos.some((k) => q[0] < k[2] && q[2] > k[0] && q[1] < k[3] && q[3] > k[1])) continue;
      postos.push(q);
      if (o.f) { x.fillStyle = "rgba(8,14,12,.72)"; x.beginPath(); x.roundRect(q[0], q[1], q[2] - q[0], 22, 11); x.fill(); }
      x.textBaseline = "middle"; x.fillStyle = `rgba(240,248,244,${o.f ? 0.95 : 0.62})`; x.fillText(o.t, x0, o.y + 1);
    }
  };

  hooks.useEffect(() => {
    if (!lista) return;
    let pede, antes = 0;
    const calmo = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const passo = (t) => {
      pede = requestAnimationFrame(passo);
      if (document.hidden || t - antes < (dedos.current.size ? 15 : 32) || tela.current?.closest(".page.away:not([data-al-volta])")) return;
      const dt = Math.min(100, t - antes);
      antes = t;
      desenhar(calmo ? 0 : t, dt, calmo);
    };
    pede = requestAnimationFrame(passo);
    return () => cancelAnimationFrame(pede);
  }, [!lista]);

  if (!lista) return html`<${Parado} />`;

  const centrar = () => { mao.current = { x: 0, y: 0, z: 1 }; setSolto(false); };
  const abrir = (p, c = null) => { if (p !== projeto || !p) centrar(); setProjeto(p); setConversa(c); };
  const ponto = (e) => { const r = tela.current.getBoundingClientRect(); return [((e.clientX - r.left) * W) / r.width, ((e.clientY - r.top) * H) / r.height]; };
  const meio = ([a, b]) => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], vao = ([a, b]) => Math.hypot(a[0] - b[0], a[1] - b[1]) || 1;
  /* Um dedo é do DashHub (troca de tela). Com o segundo, o mapa assume: cancela a troca que tenha começado e passa a mover e dar zoom */
  const desce = (e) => {
    dedos.current.set(e.pointerId, ponto(e));
    const v = [...dedos.current.values()];
    if (v.length === 1) { gesto.current = { de: v[0], dois: false }; return; }
    e.stopPropagation();
    if (!gesto.current?.dois) soltarTela(tela.current, dedos.current);
    gesto.current = { dois: true, mao: { ...mao.current }, meio: meio(v), vao: vao(v) };
    setSolto(true);
  };
  const move = (e) => {
    const g = gesto.current;
    if (!g || !dedos.current.has(e.pointerId)) return;
    dedos.current.set(e.pointerId, ponto(e));
    if (!g.dois) { const [x, y] = dedos.current.get(e.pointerId); if (Math.hypot(x - g.de[0], y - g.de[1]) > 10) g.mexeu = true; return; }
    e.stopPropagation();
    const v = [...dedos.current.values()];
    if (v.length < 2) return;
    const z = limita((g.mao.z * vao(v)) / g.vao, 0.6, 3), k = z / g.mao.z, m = meio(v), bx = W / 2 + cam.current.dx, by = H / 2;
    mao.current = { z, x: limita(m[0] - bx - (g.meio[0] - bx - g.mao.x) * k, -W * 1.2, W * 1.2), y: limita(m[1] - by - (g.meio[1] - by - g.mao.y) * k, -H * 1.2, H * 1.2) };
  };
  const sobe = (e) => {
    if (!dedos.current.has(e.pointerId)) return;
    const g = gesto.current, [px, py] = ponto(e);
    dedos.current.delete(e.pointerId);
    if (g?.dois) {
      e.stopPropagation();
      const v = [...dedos.current.values()];
      gesto.current = v.length > 1 ? { dois: true, mao: { ...mao.current }, meio: meio(v), vao: vao(v) } : v.length ? { dois: true, mao: { ...mao.current }, meio: v[0], vao: 1 } : null;
      return;
    }
    gesto.current = null;
    if (e.type !== "pointerup" || !g || g.mexeu) return;
    const perto = (l, ate) => l.map((n) => [Math.hypot(n.x - px, n.y - py), n]).filter(([d, n]) => d < (ate || n.r)).sort((a, b) => a[0] - b[0])[0]?.[1];
    const no = perto(quadro.current.nos.filter((n) => !projeto || n.projeto === projeto), 24);
    if (no) return abrir(no.projeto, no.id);
    const r = perto(quadro.current.raizes);
    if (r?.nome !== projeto) abrir(r ? r.nome : null);
  };
  const roda = (e) => { e.preventDefault(); mao.current.z = limita(mao.current.z * Math.exp(-e.deltaY * 0.0015), 0.6, 3); setSolto(true); };

  const p = projetos.find((q) => q.nome === projeto), soma = (k) => projetos.reduce((n, q) => n + q[k], 0), total = projetos.reduce((n, q) => n + q.todos.length, 0);
  return html`<div class="al al-mapa">
    <div class="al-ceu" ref=${caixa}><canvas ref=${tela} onPointerDown=${desce} onPointerMove=${move} onPointerUp=${sobe} onPointerCancel=${sobe} onWheel=${roda}></canvas></div>
    <header class="al-mapa-topo">
      <span class="al-placar"><b class=${soma("esperando") ? "e" : ""}>${soma("esperando")}</b>esperando você</span>
      <span class="al-placar"><b class="t">${soma("trabalhando")}</b>trabalhando</span>
      <span class="al-placar"><b>${soma("fundo")}</b>em segundo plano</span>
      <span class="al-placar"><b>${total}</b>${total === 1 ? "conversa" : "conversas"}</span>
      ${solto && html`<${Key} class="al-modo al-centrar" label="Centralizar o mapa" onPress=${centrar}><${Icon} name="fullscreen" size=${16} /><//>`}
      <span class="al-chave">${JANELAS.map(([n, nome]) => html`<${Key} key=${n} class=${`al-modo al-largo${dias === n ? " on" : ""}`} label=${`Mostrar conversas: ${nome}`} onPress=${() => { setDias(n); lembrar("alerta.mapa", n); abrir(null); }}>${nome}<//>`)}</span>
    </header>
    ${!projetos.length && html`<div class="al-vazio">Nenhuma conversa nesse período</div>`}
    ${!p && !solto && placas.map((pl) => { const q = redes[pl.i].p; return html`<${Key} key=${q.nome} class=${`al-placa${pl.direita ? " direita" : ""}`} label=${q.nome} style=${{ top: `${pl.y}px`, "--cor": `rgb(${q.cor.join(",")})` }} onPress=${() => abrir(q.nome)}>
      <b>${q.nome}</b><span class=${q.esperando ? "e" : q.trabalhando ? "t" : ""}>${resumir(q)}</span><span>${conversas(q.todos.length)}</span>
    <//>`; })}
    ${p && html`<${Painel} key=${p.nome} w=${w} p=${p} escolhida=${conversa} escolher=${setConversa} fechar=${() => abrir(null)} />`}
  </div>`;
}

/* ---------- Microfone ---------- */

function Mic({ w }) {
  const m = state.value.alerta_mic || {}, frente = state.value.alerta_ativo || {}, ligado = Boolean(m.ligado);
  /* O toque aparece na hora e vale até o Mac confirmar. Enquanto muda, e por 1 s depois, outros toques não contam: o segundo toque de quem achou que não pegou desligaria */
  const [quer, setQuer] = hooks.useState(null), vez = hooks.useRef(0), trava = hooks.useRef(0);
  hooks.useEffect(() => { if (quer !== null && ligado === quer && !m.mudando) setQuer(null); }, [quer, ligado, m.mudando]);
  hooks.useEffect(() => () => { vez.current = -1; }, []);
  const mudando = quer === null ? m.mudando || "" : quer ? "ligando" : "parando";
  hooks.useEffect(() => { trava.current = mudando ? Infinity : trava.current && Date.now() + 1000; }, [mudando]);
  const tocar = async () => {
    if (Date.now() < trava.current) return;
    trava.current = Infinity;
    const n = ++vez.current, soltar = () => { if (vez.current === n) setQuer(null); };
    setQuer(!ligado);
    const limite = setTimeout(soltar, 15000);
    const ok = await run(w, "alerta.falar", { ligar: !ligado });
    clearTimeout(limite);
    /* A resposta pode chegar um instante antes do estado novo */
    setTimeout(soltar, ok === false ? 0 : 1000);
  };
  const nome = mudando === "ligando" ? "Ligando…" : mudando ? "Parando…" : ligado ? (m.onde === "claude" ? "Claude ouvindo" : "Pode falar") : "Falar";
  const nota = mudando === "ligando" ? "Fale quando acender" : mudando ? "Fechando o microfone" : ligado ? m.texto || "Toque para terminar" : frente.claude ? "No Claude" : "Onde está o cursor";
  const aceso = ligado && !mudando;
  return html`<${Key} class=${`al-mic${aceso ? " ligado" : ""}${mudando ? " mudando" : ""}`} active=${aceso} label=${`Microfone: ${nome}`} onPress=${tocar}>
    <${Icon} name=${aceso ? "mic-wave" : "mic"} size=${28} />
    <span class="al-nome"><span class="al-titulo">${nome}</span><span class="al-meta">${nota}</span></span>
  <//>`;
}

/* ---------- Organizar a tela pelo tablet ---------- */

const cruza = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
const cabe = (b, C, R) => b.x >= 0 && b.y >= 0 && b.w >= 1 && b.h >= 1 && b.x + b.w <= C && b.y + b.h <= R;

/* O lugar livre mais perto de onde o bloco estava */
function vaga(b, outros, C, R) {
  let melhor = null, perto = Infinity;
  for (let y = 0; y + b.h <= R; y++) for (let x = 0; x + b.w <= C; x++) {
    const d = Math.hypot(x - b.x, y - b.y);
    if (d < perto && !outros.some((o) => cruza({ ...b, x, y }, o))) { perto = d; melhor = { ...b, x, y }; }
  }
  return melhor;
}

/* Põe o bloco no lugar novo e acomoda quem estava lá: troca, encolhe (ao aumentar) ou vai para a vaga mais perto. null = não coube */
function encaixar(blocos, novo, C, R, encolhe) {
  const antes = blocos.find((b) => b.id === novo.id), resto = blocos.filter((b) => b.id !== novo.id), bate = resto.filter((b) => cruza(b, novo));
  let certos = [...resto.filter((b) => !cruza(b, novo)), novo];
  for (const b of bate.sort((p, q) => q.w * q.h - p.w * p.h)) {
    const area = (o) => o.w * o.h, pode = (o) => o && cabe(o, C, R) && !certos.some((c) => cruza(c, o));
    /* O que sobra do vizinho em cada lado do bloco que chegou */
    const sobra = [{ ...b, x: novo.x + novo.w, w: b.x + b.w - novo.x - novo.w }, { ...b, y: novo.y + novo.h, h: b.y + b.h - novo.y - novo.h }, { ...b, w: novo.x - b.x }, { ...b, h: novo.y - b.y }].filter(pode).sort((p, q) => area(q) - area(p))[0];
    const troca = !encolhe && antes && bate.length === 1 ? { ...b, x: antes.x, y: antes.y } : null;
    /* Mesmo tamanho: troca. Vizinho grande: cede só o espaço. Senão, troca, vai para a vaga mais perto ou encolhe */
    const serve = [antes && troca && b.w === antes.w && b.h === antes.h && troca, sobra && (encolhe || area(sobra) >= area(b) * 0.45) && sobra, troca, vaga(b, certos, C, R), sobra, troca && { ...troca, w: antes.w, h: antes.h }].find(pode);
    if (!serve) return null;
    certos = [...certos, serve];
  }
  return certos;
}

/* Fora do bloco do widget, que corta o que sai dele: uma camada por cima de tudo */
function organizar(marcar) {
  if (document.querySelector(".al-org")) return;
  const deck = window.DashHub.deck.value, paginas = deck.pages, dona = paginas.flatMap((p) => p.widgets).find((b) => b.type.startsWith("alerta."));
  if (!dona) return;
  const salvar = (layout) => run(dona, "alerta.organizar", { layout });
  const nomes = new Map(paginas.flatMap((p) => p.widgets.map((b) => [b.id, b.label || TITULO[b.type] || b.type])));
  let tudo = paginas.map((p) => ({ id: p.id, nome: p.name, C: p.cols * 2, R: p.rows * 2, blocos: p.widgets.map(({ id, x, y, w: l, h }) => ({ id, x, y, w: l, h })) }));
  const inicial = JSON.stringify(tudo), passos = [];
  let atual = Math.max(0, [...document.querySelectorAll(".track > .page")].findIndex((p) => !p.classList.contains("away"))), marcado = marcar || null, aviso = "";
  const el = (tag, cls, txt) => { const n = document.createElement(tag); if (cls) n.className = cls; if (txt !== undefined) n.textContent = txt; return n; };
  const fundo = el("div", "al-org"), topo = el("header"), quadro = el("div", "al-org-quadro"), pe = el("footer");
  fundo.dataset.noswipe = "";
  fundo.append(topo, quadro, pe);
  for (const ev of ["pointerdown", "pointermove", "pointerup", "touchstart", "touchmove", "wheel"]) fundo.addEventListener(ev, (e) => e.stopPropagation());
  const fechar = () => { removeEventListener("resize", pintar); fundo.remove(); };
  const guardar = () => { passos.push(JSON.stringify(tudo)); if (passos.length > 40) passos.shift(); };
  const botao = (txt, fn, cls = "") => { const b = el("button", cls, txt); b.type = "button"; b.addEventListener("click", fn); return b; };
  const mandar = (destino) => {
    const de = tudo[atual], para = tudo[destino], b = de.blocos.find((q) => q.id === marcado), lugar = b && (vaga(b, para.blocos, para.C, para.R) || vaga({ ...b, w: Math.min(b.w, 2), h: Math.min(b.h, 2) }, para.blocos, para.C, para.R));
    if (!lugar) { aviso = `Não há espaço em ${para.nome}: diminua ou mova um bloco de lá primeiro`; return pintar(); }
    guardar();
    de.blocos = de.blocos.filter((q) => q.id !== marcado); para.blocos.push(lugar);
    atual = destino; aviso = ""; pintar();
  };

  function arrastar(e, b, no, puxa) {
    e.preventDefault();
    marcado = b.id; aviso = "";
    for (const n of quadro.children) n.classList.toggle("on", n === no);
    pintarPe();
    const p = tudo[atual], r = quadro.getBoundingClientRect(), cw = r.width / p.C, ch = r.height / p.R, x0 = e.clientX, y0 = e.clientY;
    const sombra = el("i", "al-org-sombra");
    let novo = b, ok = b && p.blocos;
    const poe = (n, q) => Object.assign(n.style, { left: `${(q.x / p.C) * 100}%`, top: `${(q.y / p.R) * 100}%`, width: `${(q.w / p.C) * 100}%`, height: `${(q.h / p.R) * 100}%` });
    poe(sombra, b); quadro.prepend(sombra); no.classList.add("indo");
    const move = (m) => {
      if (m.pointerId !== e.pointerId) return;
      const dx = m.clientX - x0, dy = m.clientY - y0;
      if (puxa) Object.assign(no.style, { width: `${Math.max(cw, b.w * cw + dx)}px`, height: `${Math.max(ch, b.h * ch + dy)}px` });
      else no.style.transform = `translate(${dx}px,${dy}px)`;
      const q = puxa ? { ...b, w: limita(b.w + Math.round(dx / cw), 1, p.C - b.x), h: limita(b.h + Math.round(dy / ch), 1, p.R - b.y) }
        : { ...b, x: limita(b.x + Math.round(dx / cw), 0, p.C - b.w), y: limita(b.y + Math.round(dy / ch), 0, p.R - b.h) };
      if (q.x === novo.x && q.y === novo.y && q.w === novo.w && q.h === novo.h) return;
      novo = q; ok = encaixar(p.blocos, novo, p.C, p.R, puxa);
      poe(sombra, novo); sombra.classList.toggle("nao", !ok);
    };
    const solta = (m) => {
      if (m.pointerId !== e.pointerId) return;
      removeEventListener("pointermove", move, true); removeEventListener("pointerup", solta, true); removeEventListener("pointercancel", solta, true);
      if (m.type === "pointerup" && ok && novo !== b) { guardar(); p.blocos = ok; } else if (!ok) aviso = "Não coube aí: diminua um bloco primeiro";
      pintar();
    };
    addEventListener("pointermove", move, true); addEventListener("pointerup", solta, true); addEventListener("pointercancel", solta, true);
  }

  function pintarPe() {
    pe.replaceChildren(el("span", aviso ? "ruim" : "", aviso || (marcado ? `${nomes.get(marcado)}: mandar para` : "Arraste para mover. Puxe o canto de baixo, à direita, para mudar o tamanho.")));
    if (marcado && !aviso) tudo.forEach((p, i) => i !== atual && pe.append(botao(p.nome, () => mandar(i))));
  }
  function pintar() {
    const p = tudo[atual];
    const abas = el("nav");
    tudo.forEach((q, i) => abas.append(botao(q.nome, () => { atual = i; marcado = null; aviso = ""; pintar(); }, i === atual ? "on" : "")));
    const volta = botao("Desfazer", () => { tudo = JSON.parse(passos.pop()); aviso = ""; pintar(); });
    volta.disabled = !passos.length;
    const salva = botao("Salvar", async () => {
      salva.disabled = true;
      const mudou = JSON.stringify(tudo) !== inicial;
      if (!mudou) return fechar();
      const layout = {};
      for (const q of tudo) for (const b of q.blocos) layout[b.id] = [q.id, b.x, b.y, b.w, b.h];
      const r = await salvar(JSON.stringify(layout)).catch(() => null);
      if (r && !r.errors?.length) fechar(); else { aviso = String(r?.errors?.[0] || "Não consegui salvar. Tente de novo."); pintar(); }
    }, "forte");
    topo.replaceChildren(el("b", "", "Organizar a tela"), abas, volta, botao("Cancelar", fechar), salva);
    quadro.style.setProperty("--c", p.C); quadro.style.setProperty("--l", p.R);
    quadro.replaceChildren(...p.blocos.map((b) => {
      const n = el("div", `al-org-bloco${b.id === marcado ? " on" : ""}`), canto = el("i");
      Object.assign(n.style, { left: `${(b.x / p.C) * 100}%`, top: `${(b.y / p.R) * 100}%`, width: `${(b.w / p.C) * 100}%`, height: `${(b.h / p.R) * 100}%` });
      n.append(el("span", "", nomes.get(b.id)), canto);
      n.addEventListener("pointerdown", (e) => arrastar(e, b, n, e.target === canto));
      return n;
    }));
    pintarPe();
  }
  pintar();
  document.body.append(fundo);
}

const TITULO = {
  "alerta.pedidos": "Precisa de você", "alerta.sessoes": "Sessões", "alerta.uso": "Uso do plano", "alerta.dias": "Tokens", "alerta.mapa": "Mapa dos projetos", "alerta.microfone": "Microfone",
  "media.player": "Tocando agora", "windows.open_windows": "Janelas abertas", "system.stats": "CPU e memória", "agents.sessions": "Agentes", "notifications": "Avisos", "notifications.list": "Avisos",
};

/* O botão mora na barra lateral, em todas as telas. O DashHub redesenha a barra, então confere de tempos em tempos */
function botaoLateral() {
  const fim = document.querySelector(".rail .rail-end");
  if (!fim || fim.querySelector(".al-org-abrir")) return;
  const b = document.createElement("button");
  b.type = "button"; b.className = "rail-btn al-org-abrir"; b.title = "Mover e redimensionar os blocos";
  b.innerHTML = '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v18M3 12h18M9 6l3-3 3 3M9 18l3 3 3-3M6 9l-3 3 3 3M18 9l3 3-3 3"/></svg><span>Organizar</span>';
  b.addEventListener("click", () => organizar());
  fim.prepend(b);
}
if (window.DashHub.editing?.value !== true) { botaoLateral(); setInterval(botaoLateral, 1000); }

/* ---------- Carrossel sem fim ---------- */

/* Nas pontas o DashHub segura o arrasto (anda só um quarto do dedo) e volta. Aqui a tela do outro extremo encosta ao lado,
   o trilho anda o que falta e, no fim, a página troca sem animação: o deslize nunca volta pelas telas do meio.
   Só age quando o próprio DashHub já aceitou o deslize, então blocos que usam o arrasto continuam com ele. */
let volta = null;
const trilho = () => document.querySelector('.deck:not([data-swipe="y"]) > .pages > .track');
const limpar = (v) => {
  v.anima?.cancel();
  v.t.style.translate = "";
  v.outra.style.transform = "";
  delete v.outra.dataset.alVolta;
  if (volta === v) volta = null;
};
function emendar(v) {
  const feito = () => { olho.disconnect(); clearTimeout(limite); limpar(v); requestAnimationFrame(() => requestAnimationFrame(() => v.t.style.removeProperty("transition"))); };
  const olho = new MutationObserver(() => { if (!v.outra.classList.contains("away")) feito(); });
  const limite = setTimeout(feito, 400);
  v.t.style.setProperty("transition", "none", "important");
  olho.observe(v.t, { attributes: true, subtree: true, attributeFilter: ["class"] });
  document.querySelectorAll(".rail > .rail-btn")[v.destino]?.click();
}
addEventListener("pointerdown", () => { if (volta?.anima) { const v = volta; v.anima.onfinish = null; v.vai ? emendar(v) : limpar(v); } }, true);
addEventListener("pointermove", (e) => {
  const t = volta?.t || trilho();
  if (!t || volta?.anima) return;
  /* O navegador escreve "-200% - 12px" para um valor negativo */
  const m = /% ([+-]) (-?[\d.]+)px/.exec(t.style.transform), puxou = m ? Number(m[2]) * (m[1] === "-" ? -1 : 1) : 0;
  if (!volta) {
    if (!puxou || t.style.transition !== "none") return;
    const paginas = [...t.children].filter((p) => p.classList.contains("page")), n = paginas.length, i = paginas.findIndex((p) => p.getAttribute("aria-hidden") !== "true");
    const fim = i === n - 1 && puxou < 0, inicio = i === 0 && puxou > 0;
    if (n < 2 || (!fim && !inicio)) return;
    const destino = fim ? 0 : n - 1;
    volta = { t, destino, outra: paginas[destino], lado: fim ? 1 : -1, id: e.pointerId, desde: e.timeStamp, dx: 0 };
    volta.outra.dataset.alVolta = "";
    volta.outra.style.transform = `translateX(${volta.lado * n * 100}%)`;
  }
  if (e.pointerId !== volta.id) return;
  /* Mudou de ideia e puxou para dentro: aí o DashHub já anda igual ao dedo */
  const fora = Math.sign(puxou) === -volta.lado;
  volta.dx = fora ? puxou * 4 : 0;
  volta.t.style.translate = fora ? `${puxou * 3}px` : "";
});
const soltou = (e) => {
  const v = volta;
  if (!v || v.anima || e.pointerId !== v.id) return;
  const W = v.t.clientWidth, d = Math.abs(v.dx);
  v.vai = e.type === "pointerup" && (d > Math.min(Math.max(W * 0.18, 60), 180) || (d > 30 && e.timeStamp - v.desde < 300));
  const estilo = getComputedStyle(v.t), ms = parseFloat(estilo.getPropertyValue("--slide")) || 180;
  v.anima = v.t.animate([{ translate: v.t.style.translate || "0px" }, { translate: v.vai ? `${-v.lado * W}px` : "0px" }], { duration: ms, easing: estilo.getPropertyValue("--ease").trim() || "ease-out", fill: "forwards" });
  v.anima.onfinish = () => (v.vai ? emendar(v) : limpar(v));
};
addEventListener("pointerup", soltou);
addEventListener("pointercancel", soltou);

/* Segurar o dedo em um bloco também abre, com ele já escolhido */
let segura = null;
const larga = () => { clearTimeout(segura?.relogio); segura = null; };
addEventListener("pointerdown", (e) => {
  larga();
  const bloco = e.target.closest?.(".deck .tile");
  if (!e.isPrimary || e.button || !bloco || e.target.closest("canvas, input, [role=slider], .slider") || document.querySelector(".al-org")) return;
  const alvo = e.target;
  segura = { x: e.clientX, y: e.clientY, relogio: setTimeout(() => {
    segura = null;
    alvo.dispatchEvent(new PointerEvent("pointercancel", { bubbles: true, pointerId: e.pointerId }));
    const engole = (c) => { c.preventDefault(); c.stopPropagation(); };
    addEventListener("click", engole, true);
    const fim = () => { removeEventListener("pointerup", fim, true); removeEventListener("pointercancel", fim, true); setTimeout(() => removeEventListener("click", engole, true), 60); };
    addEventListener("pointerup", fim, true); addEventListener("pointercancel", fim, true);
    navigator.vibrate?.(20);
    organizar(bloco.dataset.id);
  }, 650) };
}, true);
addEventListener("pointermove", (e) => { if (segura && Math.hypot(e.clientX - segura.x, e.clientY - segura.y) > 10) larga(); }, true);
for (const ev of ["pointerup", "pointercancel"]) addEventListener(ev, larga, true);

registerWidget("alerta.mapa", Mapa);
registerWidget("alerta.microfone", Mic);
registerWidget("alerta.pedidos", Pedidos);
registerWidget("alerta.sessoes", Sessoes);
registerWidget("alerta.uso", Uso);
registerWidget("alerta.dias", Dias);

/* ---------- Cor das barras de CPU, memória e GPU ---------- */

/* O DashHub só destaca acima de 85%. O nível vem da posição da barra: verde até 70%, amarelo até 90%, vermelho daí em diante */
const pintar = (barra) => {
  const m = /translateX\((-?[\d.]+)%\)/.exec(barra.querySelector(".bar-fill")?.style.transform || ""), texto = barra.querySelector(".bar-text")?.textContent || "";
  const v = m ? 100 + Number(m[1]) : 0, uso = !m || texto.includes("…") ? "" : v >= 90 ? "alto" : v >= 70 ? "medio" : "bom";
  if ((barra.dataset.alUso || "") !== uso) barra.dataset.alUso = uso;
};
const BARRA = ":is(.tile, .tile *):not(.ranks) > .bars > .bar";
/* Os ícones cinza das janelas abertas ficariam um dia no cache do tablet: outro endereço, ícone novo */
const colorir = (n) => n.querySelectorAll('img[src^="/p/windows/window_icon"]:not([src*="&cor="])').forEach((i) => { i.src = `${i.getAttribute("src")}&cor=1`; });
colorir(document);
new MutationObserver((lista) => {
  const vistas = new Set();
  for (const m of lista) {
    if (m.type === "attributes") { const b = m.target.matches(".bar-fill") && m.target.closest(BARRA); if (b) vistas.add(b); }
    else for (const n of m.addedNodes) if (n.nodeType === 1) { colorir(n); if (n.matches(BARRA)) vistas.add(n); else n.querySelectorAll(BARRA).forEach((b) => vistas.add(b)); }
  }
  vistas.forEach(pintar);
}).observe(document.body, { subtree: true, childList: true, attributes: true, attributeFilter: ["style"] });
document.querySelectorAll(BARRA).forEach(pintar);

/* ---------- Quadro da música ---------- */

/* Toque no nome da música: letra. Em qualquer outro lugar: tocar ou pausar. Para a esquerda, próxima; para a direita, anterior; para cima, tela cheia com a letra.
   Aciona os botões do próprio player. A barra de tempo continua com o arrasto dela. */
const QUADRO = '.deck .tile[data-type="media.player"] .mp';
let musica = null, engolirToque = false;
const pecas = (q) => [...q.querySelectorAll(":scope > .mp-artbtn, :scope > .mp-info")];
const mexer = (q, dx) => pecas(q).forEach((x) => { x.style.translate = dx ? `${dx}px` : ""; x.style.opacity = dx ? 1 - Math.min(0.5, Math.abs(dx) / 400) : ""; });
const devolver = (q, dx, sai) => {
  mexer(q, 0);
  const suave = { duration: sai ? 380 : 220, easing: "cubic-bezier(0.16, 1, 0.3, 1)" };
  pecas(q).forEach((x) => x.animate(sai ? [{ translate: `${-Math.sign(dx) * 90}px`, opacity: 0 }, { translate: "0px", opacity: 1 }] : [{ translate: `${dx}px` }, { translate: "0px" }], suave));
};
addEventListener("pointerdown", (e) => {
  engolirToque = false;
  const q = e.target.closest?.(QUADRO);
  if (musica || !e.isPrimary || e.button || !q || e.target.closest(".mp-seek, a")) return;
  /* Aqui o arrasto troca de música, não de tela */
  e.stopPropagation();
  musica = { q, id: e.pointerId, x: e.clientX, y: e.clientY, desde: e.timeStamp, dx: 0, dy: 0 };
}, true);
addEventListener("pointermove", (e) => {
  const g = musica;
  if (!g || e.pointerId !== g.id) return;
  g.dx = e.clientX - g.x; g.dy = e.clientY - g.y;
  if (!g.eixo && Math.hypot(g.dx, g.dy) > 10) { g.eixo = Math.abs(g.dx) > Math.abs(g.dy) ? "x" : "y"; engolirToque = true; }
  if (g.eixo === "x") mexer(g.q, g.dx * 0.6);
}, true);
const largouMusica = (e) => {
  const g = musica;
  if (!g || e.pointerId !== g.id) return;
  musica = null;
  if (e.type === "pointercancel") { engolirToque = true; if (g.eixo === "x") devolver(g.q, g.dx * 0.6); return; }
  const rapido = e.timeStamp - g.desde < 300, foi = (d) => Math.abs(d) > 70 || (rapido && Math.abs(d) > 30);
  if (g.eixo === "x") {
    const [antes, depois] = g.q.querySelectorAll(".mp-ctrl > .mp-btn:not(.mp-main)"), botao = g.dx < 0 ? depois : antes, vai = foi(g.dx) && botao && !botao.disabled;
    devolver(g.q, g.dx * 0.6, vai);
    if (vai) botao.click();
  } else if (g.eixo === "y" && g.dy < 0 && foi(g.dy)) g.q.querySelector(":scope > .mp-artbtn")?.click();
};
addEventListener("pointerup", largouMusica, true);
addEventListener("pointercancel", largouMusica, true);
addEventListener("click", (e) => {
  /* Os cliques que este código faz passam direto */
  if (!e.isTrusted || !e.detail) return;
  const q = e.target.closest?.(QUADRO);
  if (!q || e.target.closest(".mp-seek, a")) return;
  if (!engolirToque && e.target.closest(".mp-btn")) return;
  e.preventDefault(); e.stopPropagation();
  if (engolirToque) return;
  /* O botão da capa é do player e abre a tela cheia, com a letra */
  const capa = e.target.closest(".mp-info") && q.querySelector(":scope > .mp-artbtn");
  (capa || q.querySelector(".mp-main"))?.click();
}, true);

/* ---------- Cor da capa no quadro inteiro ---------- */

/* O DashHub esconde o fundo desfocado quando a capa falha uma vez e não o mostra de novo. Aqui, cada capa que carrega
   vira uma miniatura desfocada, e ela é o fundo: volta sempre junto com a capa. */
const espalhar = (img) => {
  const q = img.closest(".mp.d-ambient");
  if (!q || !img.naturalWidth || q.dataset.alCapa === img.src) return;
  try {
    const mini = Object.assign(document.createElement("canvas"), { width: 12, height: 12 }), c = Object.assign(document.createElement("canvas"), { width: 96, height: 96 }), x = c.getContext("2d");
    mini.getContext("2d").drawImage(img, 0, 0, 12, 12);
    x.imageSmoothingQuality = "high";
    x.filter = "blur(9px) saturate(1.5)";
    x.drawImage(mini, -14, -14, 124, 124);
    x.filter = "none";
    /* Escurece para o texto branco continuar legível em capa clara */
    const px = x.getImageData(0, 0, 96, 96).data;
    let luz = 0;
    for (let i = 0; i < px.length; i += 4) luz += px[i] * 0.3 + px[i + 1] * 0.59 + px[i + 2] * 0.11;
    x.fillStyle = `rgb(8 10 12 / ${limita(1 - 62 / (luz / (px.length / 4) || 1), 0.12, 0.72)})`;
    x.fillRect(0, 0, 96, 96);
    q.style.setProperty("--al-capa", `url(${c.toDataURL("image/png")})`);
    q.dataset.alCapa = img.src;
  } catch { /* capa de outro site: fica o fundo do DashHub */ }
};
/* No documento: o "load" de uma imagem não chega à janela */
document.addEventListener("load", (e) => { if (e.target.matches?.(".mp-art")) espalhar(e.target); }, true);
document.querySelectorAll(".mp-art").forEach((i) => i.complete && espalhar(i));

/* ---------- Luz do que está ativo, na cor do ícone ---------- */

/* A cor que mais pesa no ícone: pixels vivos contam mais que branco, preto e cinza */
const coresDeIcone = new Map();
const corDoIcone = (img) => {
  const alvo = img.closest(".key, .win");
  if (!alvo || !img.naturalWidth) return;
  let cor = coresDeIcone.get(img.src);
  if (cor === undefined) {
    cor = "";
    try {
      const c = Object.assign(document.createElement("canvas"), { width: 24, height: 24 }), x = c.getContext("2d"), t = [0, 0, 0, 0];
      x.drawImage(img, 0, 0, 24, 24);
      const px = x.getImageData(0, 0, 24, 24).data;
      for (let i = 0; i < px.length; i += 4) {
        const [r, g, b, a] = px.subarray(i, i + 4), max = Math.max(r, g, b), peso = (a / 255) * ((max - Math.min(r, g, b)) / 255) ** 2;
        t[0] += r * peso; t[1] += g * peso; t[2] += b * peso; t[3] += peso;
      }
      /* Ícone sem cor (preto, branco): luz neutra. Os outros sobem até uma claridade que apareça no fundo escuro */
      if (t[3] < 4) cor = "190 205 215";
      else { const rgb = t.slice(0, 3).map((v) => v / t[3]), k = 235 / Math.max(...rgb); cor = rgb.map((v) => Math.min(255, Math.round(v * k))).join(" "); }
    } catch { /* imagem de fora: fica o verde do tema */ }
    coresDeIcone.set(img.src, cor);
  }
  if (cor) alvo.style.setProperty("--al-cor", cor); else alvo.style.removeProperty("--al-cor");
};
const ICONE = ".key > .icon-img, .win-icon img";
document.addEventListener("load", (e) => { if (e.target.matches?.(ICONE)) corDoIcone(e.target); }, true);
document.querySelectorAll(ICONE).forEach((i) => i.complete && corDoIcone(i));
