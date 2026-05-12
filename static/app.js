function formatMoney(value) {
  return `Rs. ${Number(value || 0).toLocaleString("en-IN", {
    minimumFractionDigits: 0,
    maximumFractionDigits: 0
  })}`;
}

function drawBarChart(canvas, rows) {
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  const width = canvas.width = canvas.clientWidth * devicePixelRatio;
  const height = canvas.height = canvas.clientHeight * devicePixelRatio;
  ctx.scale(devicePixelRatio, devicePixelRatio);
  const w = canvas.clientWidth;
  const h = canvas.clientHeight;
  ctx.clearRect(0, 0, w, h);

  if (!rows.length) {
    ctx.fillStyle = "#667085";
    ctx.font = "14px sans-serif";
    ctx.fillText("Add transactions to see monthly trends.", 16, 32);
    return;
  }

  const max = Math.max(...rows.flatMap((r) => [Number(r.income || 0), Number(r.expense || 0)]), 1);
  const pad = 34;
  const group = (w - pad * 2) / rows.length;
  ctx.strokeStyle = "#dfe5ef";
  ctx.beginPath();
  ctx.moveTo(pad, h - pad);
  ctx.lineTo(w - 14, h - pad);
  ctx.stroke();

  rows.forEach((row, index) => {
    const x = pad + index * group + group * 0.2;
    const barW = Math.max(12, group * 0.22);
    const incomeH = (Number(row.income || 0) / max) * (h - pad * 2);
    const expenseH = (Number(row.expense || 0) / max) * (h - pad * 2);
    ctx.fillStyle = "#2a9d8f";
    ctx.fillRect(x, h - pad - incomeH, barW, incomeH);
    ctx.fillStyle = "#d64545";
    ctx.fillRect(x + barW + 5, h - pad - expenseH, barW, expenseH);
    ctx.fillStyle = "#667085";
    ctx.font = "11px sans-serif";
    ctx.fillText(row.month.slice(5), x, h - 10);
  });
}

function drawDonutChart(canvas, rows) {
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  canvas.width = canvas.clientWidth * devicePixelRatio;
  canvas.height = canvas.clientHeight * devicePixelRatio;
  ctx.scale(devicePixelRatio, devicePixelRatio);
  const w = canvas.clientWidth;
  const h = canvas.clientHeight;
  const cx = w / 2;
  const cy = h / 2 - 6;
  const radius = Math.min(w, h) * 0.29;
  const total = rows.reduce((sum, item) => sum + Number(item.total || 0), 0);
  const colors = ["#116466", "#f4a261", "#3a86ff", "#2a9d8f", "#d64545", "#8d6cab"];
  ctx.clearRect(0, 0, w, h);

  if (!total) {
    ctx.fillStyle = "#667085";
    ctx.font = "14px sans-serif";
    ctx.fillText("No expense data yet.", 16, 32);
    return;
  }

  let start = -Math.PI / 2;
  rows.forEach((row, index) => {
    const value = Number(row.total || 0);
    const angle = (value / total) * Math.PI * 2;
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.fillStyle = colors[index % colors.length];
    ctx.arc(cx, cy, radius, start, start + angle);
    ctx.fill();
    start += angle;
  });

  ctx.beginPath();
  ctx.fillStyle = "#fff";
  ctx.arc(cx, cy, radius * 0.58, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = "#182033";
  ctx.font = "700 15px sans-serif";
  ctx.textAlign = "center";
  ctx.fillText(formatMoney(total), cx, cy + 5);
  ctx.textAlign = "left";

  rows.slice(0, 5).forEach((row, index) => {
    const y = h - 22 - index * 20;
    ctx.fillStyle = colors[index % colors.length];
    ctx.fillRect(14, y - 10, 10, 10);
    ctx.fillStyle = "#667085";
    ctx.font = "12px sans-serif";
    ctx.fillText(`${row.category} ${formatMoney(row.total)}`, 30, y);
  });
}

function drawDashboardCharts() {
  const data = window.smartSaverCharts || { monthly: [], categories: [] };
  drawBarChart(document.getElementById("monthlyChart"), data.monthly || []);
  drawDonutChart(document.getElementById("categoryChart"), data.categories || []);
}

window.addEventListener("resize", () => {
  if (window.smartSaverCharts) drawDashboardCharts();
});

document.addEventListener("click", async (event) => {
  const toggle = event.target.closest("[data-toggle]");
  if (toggle) {
    const target = document.querySelector(toggle.dataset.toggle);
    if (target) target.hidden = !target.hidden;
    return;
  }

  const button = event.target.closest("[data-copy]");
  if (!button) return;
  const target = document.querySelector(button.dataset.copy);
  if (!target) return;
  await navigator.clipboard.writeText(target.textContent.trim());
  const oldText = button.textContent;
  button.textContent = "Copied";
  setTimeout(() => {
    button.textContent = oldText;
  }, 1200);
});
