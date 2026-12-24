const $ = (id) => document.getElementById(id);
const numero = (v, casas = 2) => v.toLocaleString("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas });
const dataBR = (iso) => iso.split("-").reverse().join("/");
const cor = (nome) => getComputedStyle(document.documentElement).getPropertyValue(nome).trim();

const CARTOES = [
  { chave: "selic", titulo: "Selic meta", sufixo: "%", unidade: " p.p.", base: "desde a última mudança" },
  { chave: "ipca_12m", titulo: "IPCA 12m", sufixo: "%", unidade: " p.p.", base: "no mês" },
  { chave: "juro_real", titulo: "Juro real", sufixo: "%", unidade: " p.p.", base: "no mês" },
  { chave: "usd_brl", titulo: "USD/BRL", prefixo: "R$ ", casas: 4, unidade: "%", base: "em 30 dias" },
];

let painel = null;
let meses = 12;

function minigrafico(valores) {
  if (valores.length < 2) return "";
  const min = Math.min(...valores);
  const faixa = Math.max(...valores) - min;
  const pontos = valores.map((v, i) => {
    const y = faixa ? 32 - ((v - min) / faixa) * 30 : 17;
    return `${(i / (valores.length - 1)) * 200},${y}`;
  });
  return `<svg viewBox="0 0 200 34" preserveAspectRatio="none" aria-hidden="true"><polyline vector-effect="non-scaling-stroke" points="${pontos.join(" ")}"/></svg>`;
}

function cartao(c) {
  const d = painel.cartoes[c.chave];
  const valor = d.valor === null ? "—" : (c.prefixo || "") + numero(d.valor, c.casas) + (c.sufixo || "");
  let variacao = "Sem base de comparação";
  if (d.variacao !== null) {
    const sinal = d.variacao > 0 ? "+" : "";
    variacao = `<span class="${d.variacao < 0 ? "queda" : ""}">${sinal}${numero(d.variacao)}${c.unidade}</span> ${c.base}`;
  }
  return `<article class="cartao"><h3>${c.titulo}</h3><p class="valor">${valor}</p><p class="nota">${variacao}</p>${minigrafico(d.mini)}</article>`;
}

function recorte(pontos, fim) {
  if (!meses) return pontos;
  const inicio = new Date(fim);
  inicio.setUTCMonth(inicio.getUTCMonth() - meses);
  const corte = inicio.toISOString().slice(0, 10);
  return pontos.filter(([data]) => data >= corte);
}

function desenhar(id, series, fim) {
  const tracos = series.map(([chave, nome, tom, forma]) => {
    const pontos = recorte(painel.series[chave], fim);
    return {
      name: nome,
      x: pontos.map((p) => p[0]),
      y: pontos.map((p) => p[1]),
      mode: pontos.length < 3 ? "markers" : "lines",
      line: { color: cor(tom), width: 1.5, shape: forma || "linear" },
      marker: { color: cor(tom) },
      hovertemplate: "%{y:.2f}",
    };
  });
  const eixo = { gridcolor: cor("--gray"), linecolor: cor("--gray"), zeroline: false };
  Plotly.react(id, tracos, {
    paper_bgcolor: "rgba(0,0,0,0)",
    plot_bgcolor: "rgba(0,0,0,0)",
    font: { family: "DM Sans, sans-serif", size: 11, color: cor("--muted") },
    margin: { l: 44, r: 8, t: 8, b: 30 },
    separators: ",.",
    hovermode: "x unified",
    hoverlabel: { bgcolor: cor("--black"), bordercolor: cor("--gray"), font: { color: cor("--ice") } },
    showlegend: series.length > 1,
    legend: { orientation: "h", y: 1.12 },
    xaxis: { ...eixo, type: "date", hoverformat: "%d/%m/%Y" },
    yaxis: eixo,
  }, { responsive: true, displayModeBar: false });
}

function graficos() {
  document.querySelectorAll("#periodos button").forEach((b) => b.setAttribute("aria-pressed", Number(b.dataset.meses) === meses));
  const fim = Object.values(painel.series).flatMap((s) => s.slice(-1).map((p) => p[0])).sort().pop();
  if (!window.Plotly) {
    document.querySelectorAll(".grafico").forEach((el) => (el.textContent = "Não foi possível carregar a biblioteca de gráficos."));
    return;
  }
  desenhar("g-taxas", [["selic", "Selic meta", "--accent", "hv"], ["ipca_12m", "IPCA 12m", "--ice"]], fim);
  desenhar("g-real", [["juro_real", "Juro real", "--accent"]], fim);
  desenhar("g-cambio", [["usd_brl", "USD/BRL", "--accent"]], fim);
}

async function pedir(url, opcoes) {
  const resposta = await fetch(url, opcoes);
  if (!resposta.ok) throw new Error(`HTTP ${resposta.status}`);
  return resposta.json();
}

async function carregar(atualizar = false) {
  const botao = $("atualizar");
  const estado = $("estado");
  const aviso = $("aviso");
  botao.disabled = true;
  botao.textContent = atualizar ? "Atualizando…" : "Atualizar";
  if (!painel) {
    estado.hidden = false;
    estado.textContent = "Carregando indicadores…";
  }
  try {
    const status = atualizar ? (await pedir("/api/ingest", { method: "POST" })).status : {};
    painel = await pedir("/api/dashboard");
    const falhou = Object.values(status).some((s) => s !== "bcb_sgs");
    aviso.hidden = !(painel.fallback || falhou);
    aviso.textContent = painel.fallback
      ? "Dados de demonstração (fallback offline). Os valores não são do mercado. Use “Atualizar” para consultar o Banco Central."
      : "Não foi possível consultar o Banco Central. Exibindo os últimos dados salvos.";
    $("fonte").textContent = painel.fallback ? "demonstração offline" : "Banco Central do Brasil (SGS)";
    const ultima = Object.values(painel.cartoes).map((c) => c.data).filter(Boolean).sort().pop();
    $("data").textContent = ultima ? dataBR(ultima) : "—";
    $("cartoes").innerHTML = CARTOES.map(cartao).join("");
    estado.hidden = true;
    $("painel").hidden = false;
    graficos();
    iniciarCenario();
  } catch (erro) {
    console.error(erro);
    if (painel) {
      aviso.hidden = false;
      aviso.textContent = "Falha ao atualizar. Os dados na tela são os anteriores. Tente novamente.";
    } else {
      estado.textContent = "Não foi possível carregar os indicadores. Verifique se a API está no ar.";
      const tentar = document.createElement("button");
      tentar.textContent = "Tentar novamente";
      tentar.onclick = () => carregar();
      estado.append(tentar);
    }
  } finally {
    botao.disabled = false;
    botao.textContent = "Atualizar";
  }
}

const CAMERA = { eye: { x: -1.6, y: -1.6, z: 0.9 }, center: { x: 0, y: 0, z: 0 }, up: { x: 0, y: 0, z: 1 } };
const fisher = (selic, ipca) => ((1 + selic / 100) / (1 + ipca / 100) - 1) * 100;
const faixa = (min, max) => Array.from({ length: max - min + 1 }, (_, i) => min + i);
let camera = structuredClone(CAMERA);

function iniciarCenario() {
  $("sim-selic").value = painel.cartoes.selic.valor ?? 10;
  $("sim-ipca").value = (painel.cartoes.ipca_12m.valor ?? 4).toFixed(2);
  simular();
}

function simular() {
  const selic = Number($("sim-selic").value);
  const ipca = Number($("sim-ipca").value);
  const real = fisher(selic, ipca);
  $("out-selic").textContent = `${numero(selic)}%`;
  $("out-ipca").textContent = `${numero(ipca)}%`;
  $("sim-real").textContent = `${numero(real)}%`;

  const { corte, restritivo, moderado } = painel.regimes;
  const leitura = real >= corte ? restritivo : moderado;
  $("regime").textContent = leitura.titulo;
  $("renda-fixa").textContent = leitura.renda_fixa;
  $("renda-variavel").textContent = leitura.renda_variavel;

  const atual = { selic: painel.cartoes.selic.valor, ipca: painel.cartoes.ipca_12m.valor };
  const temAtual = atual.selic !== null && atual.ipca !== null;
  const simulado = !temAtual || Math.abs(selic - atual.selic) > 0.005 || Math.abs(ipca - atual.ipca) > 0.005;
  $("leitura-base").textContent = `${simulado ? "Cenário simulado" : "Cenário atual"}. Regime restritivo a partir de ${numero(corte, 1)}% de juro real.`;
  if (window.Plotly) superficie({ selic, ipca, real }, temAtual ? atual : null);
}

function superficie(sim, atual) {
  const x = faixa(2, 20);
  const y = faixa(-1, 14);
  const ponto = (nome, s, i, tom, simbolo) => ({
    type: "scatter3d",
    mode: "markers",
    name: nome,
    x: [s],
    y: [i],
    z: [fisher(s, i)],
    marker: { size: 6, color: cor(tom), symbol: simbolo },
    hovertemplate: "Selic %{x:.2f}%<br>IPCA %{y:.2f}%<br>Real %{z:.2f}%",
  });
  const tracos = [
    {
      type: "surface",
      x,
      y,
      z: y.map((i) => x.map((s) => fisher(s, i))),
      colorscale: [[0, cor("--gray")], [1, cor("--accent")]],
      showscale: false,
      opacity: 0.85,
      hovertemplate: "Selic %{x:.2f}%<br>IPCA %{y:.2f}%<br>Real %{z:.2f}%<extra></extra>",
    },
    ponto("Simulado", sim.selic, sim.ipca, "--ice", "circle"),
  ];
  if (atual) tracos.push(ponto("Atual", atual.selic, atual.ipca, "--accent", "diamond"));
  const eixo = (titulo) => ({ title: { text: titulo }, gridcolor: cor("--gray"), zerolinecolor: cor("--muted") });
  Plotly.react("g-3d", tracos, {
    paper_bgcolor: "rgba(0,0,0,0)",
    font: { family: "DM Sans, sans-serif", size: 11, color: cor("--muted") },
    margin: { l: 0, r: 0, t: 0, b: 0 },
    separators: ",.",
    legend: { orientation: "h" },
    uirevision: "cenario",
    scene: { xaxis: eixo("Selic"), yaxis: eixo("IPCA"), zaxis: eixo("Juro real"), camera: structuredClone(camera) },
  }, { responsive: true, displayModeBar: false });
}

function moverCamera(e) {
  const passos = { ArrowLeft: [-0.15, 1, 0], ArrowRight: [0.15, 1, 0], ArrowUp: [0, 1, 0.2], ArrowDown: [0, 1, -0.2], "+": [0, 0.9, 0], "-": [0, 1.1, 0] };
  if (!passos[e.key] || !window.Plotly) return;
  e.preventDefault();
  const [giro, zoom, altura] = passos[e.key];
  const atual = $("g-3d")._fullLayout.scene._scene.getCamera();
  const { x, y, z } = atual.eye;
  atual.eye = {
    x: (x * Math.cos(giro) - y * Math.sin(giro)) * zoom,
    y: (x * Math.sin(giro) + y * Math.cos(giro)) * zoom,
    z: z * zoom + altura,
  };
  camera = atual;
  Plotly.relayout("g-3d", { "scene.camera": structuredClone(camera) });
}

$("sim-selic").addEventListener("input", simular);
$("sim-ipca").addEventListener("input", simular);
$("sim-reset").addEventListener("click", iniciarCenario);
$("g-3d").addEventListener("keydown", moverCamera);
$("camera").addEventListener("click", () => {
  camera = structuredClone(CAMERA);
  if (window.Plotly) Plotly.relayout("g-3d", { "scene.camera": structuredClone(camera) });
});
$("atualizar").addEventListener("click", () => carregar(true));
$("periodos").addEventListener("click", (e) => {
  const botao = e.target.closest("button");
  if (!botao) return;
  meses = Number(botao.dataset.meses);
  graficos();
});
carregar();
