function drawSeries(series) {
  const canvas = document.getElementById("macro-canvas");
  const ctx = canvas.getContext("2d");
  const w = canvas.width;
  const h = canvas.height;
  const pad = 32;
  ctx.clearRect(0, 0, w, h);

  const selic = series.Selic_Meta || [];
  const usd = series.USD_BRL || [];
  if (!selic.length && !usd.length) return;

  function plot(arr, color) {
    if (!arr.length) return;
    const minV = Math.min(...arr) * 0.95;
    const maxV = Math.max(...arr) * 1.05;
    const toX = (i) => pad + (i / Math.max(arr.length - 1, 1)) * (w - pad * 2);
    const toY = (v) => h - pad - ((v - minV) / (maxV - minV || 1)) * (h - pad * 2);

    ctx.strokeStyle = color;
    ctx.lineWidth = 2.2;
    ctx.beginPath();
    arr.forEach((v, i) => {
      const x = toX(i);
      const y = toY(v);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.stroke();
  }

  plot(usd, "#38bdf8");
  plot(selic, "#10b981");
}

async function loadDashboard() {
  const res = await fetch("/api/dashboard");
  const data = await res.json();

  document.getElementById("kpi-selic").textContent = `${data.kpis.selic.toFixed(2)}%`;
  document.getElementById("kpi-ipca").textContent = `${data.kpis.ipca_12m.toFixed(2)}%`;
  document.getElementById("kpi-usd").textContent = `R$ ${data.kpis.usd_brl.toFixed(2)}`;
  document.getElementById("kpi-real").textContent = data.kpis.real_rate_approx;

  document.getElementById("regime-stance").textContent = data.regime.stance;
  document.getElementById("regime-rf").textContent = data.regime.renda_fixa;
  document.getElementById("regime-rv").textContent = data.regime.renda_variavel;

  drawSeries(data.series);

  document.getElementById("rows-body").innerHTML = data.recent_rows
    .map(
      (r) => `
      <tr>
        <td><strong>${r.series_name}</strong></td>
        <td>${r.ref_date}</td>
        <td>${r.value.toFixed(2)}</td>
      </tr>`
    )
    .join("");
}

document.getElementById("btn-ingest").addEventListener("click", async () => {
  const btn = document.getElementById("btn-ingest");
  btn.disabled = true;
  btn.textContent = "A atualizar...";
  try {
    const res = await fetch("/api/ingest", { method: "POST" });
    const out = await res.json();
    document.getElementById("ingest-msg").textContent = `Fontes: ${JSON.stringify(out.status)}`;
    await loadDashboard();
  } finally {
    btn.disabled = false;
    btn.textContent = "Atualizar Séries";
  }
});

loadDashboard();