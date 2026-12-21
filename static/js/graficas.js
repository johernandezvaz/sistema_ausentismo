(() => {
  const fuente = document.getElementById("datos-graficas");
  if (!fuente) return;
  const datos = JSON.parse(fuente.textContent);
  const css = getComputedStyle(document.documentElement);
  const color = (nombre) => css.getPropertyValue(`--${nombre}`).trim();
  const PRIMARY = color("primary"), INK = color("ink"), MUTED = color("muted"), BORDER = color("border");
  const pct = (v) => (v == null ? "—" : `${v.toFixed(1)} %`);
  const dias = (v) => `${v.toLocaleString("es-MX")} día${v === 1 ? "" : "s"}`;

  Chart.defaults.font.size = 12;
  Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
  Chart.defaults.color = MUTED;
  Chart.defaults.maintainAspectRatio = false;
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) Chart.defaults.animation = false;
  Object.assign(Chart.defaults.plugins.tooltip, {
    backgroundColor: color("navy"), padding: 12, cornerRadius: 10, boxPadding: 4, titleFont: { weight: 700 }, bodySpacing: 4,
  });
  Chart.defaults.plugins.legend.display = false;

  const renglones = (texto, max = 18) => texto.split(" ").reduce((filas, palabra) => {
    const ultima = filas[filas.length - 1];
    if (ultima && `${ultima} ${palabra}`.length <= max) filas[filas.length - 1] = `${ultima} ${palabra}`;
    else filas.push(palabra);
    return filas;
  }, []);

  const etiquetasDirectas = {
    id: "etiquetasDirectas",
    afterDatasetsDraw(chart, _, { textos, soloMaximo }) {
      if (!textos) return;
      const { ctx } = chart;
      ctx.save();
      ctx.font = `600 12px ${Chart.defaults.font.family}`;
      ctx.fillStyle = INK;
      if (soloMaximo != null) {
        const punto = chart.getDatasetMeta(0).data[soloMaximo];
        if (punto) {
          ctx.textAlign = punto.x < chart.chartArea.left + 30 ? "left" : punto.x > chart.chartArea.right - 30 ? "right" : "center";
          ctx.fillText(textos[soloMaximo], punto.x, punto.y - 12);
        }
      } else {
        ctx.textBaseline = "middle";
        textos.forEach((texto, i) => {
          const barras = chart.data.datasets.map((_, d) => chart.getDatasetMeta(d).data[i]).filter((b) => b && Number.isFinite(b.x));
          if (barras.length) ctx.fillText(texto, Math.max(...barras.map((b) => b.x)) + 8, barras[0].y);
        });
      }
      ctx.restore();
    },
  };

  const ejeValor = (formato) => ({
    beginAtZero: true, grace: "5%", border: { display: false }, grid: { color: BORDER },
    ticks: { callback: formato, maxTicksLimit: 6, precision: 0 },
  });
  const ejeCategoria = { border: { color: BORDER }, grid: { display: false }, ticks: { autoSkip: false } };
  const barra = { maxBarThickness: 16, borderRadius: { topRight: 4, bottomRight: 4 }, borderSkipped: "start" };

  const horizontales = (lienzo, etiquetas, datasets, { formato, textos, tooltip, apilada = false }) => {
    lienzo.parentElement.style.height = `${etiquetas.length * (apilada ? 38 : 40) + 48}px`;
    return new Chart(lienzo, {
      type: "bar",
      data: { labels: etiquetas.map((e) => renglones(e)), datasets },
      plugins: [etiquetasDirectas],
      options: {
        indexAxis: "y",
        layout: { padding: { right: 56 } },
        interaction: { mode: apilada ? "nearest" : "index", axis: "y", intersect: apilada },
        scales: { x: { ...ejeValor(formato), stacked: apilada }, y: { ...ejeCategoria, stacked: apilada } },
        plugins: {
          etiquetasDirectas: { textos },
          tooltip: { callbacks: { title: ([i]) => etiquetas[i.dataIndex], ...tooltip } },
        },
      },
    });
  };

  const tipos = {
    departamentos(lienzo, d) {
      horizontales(lienzo, d.etiquetas, [{ ...barra, data: d.valores, backgroundColor: PRIMARY }], {
        formato: (v) => `${v} %`,
        textos: d.valores.map(pct),
        tooltip: { label: (i) => pct(i.raw), afterLabel: (i) => d.detalle[i.dataIndex] },
      });
    },
    tipos(lienzo, d) {
      horizontales(lienzo, d.etiquetas, [{ ...barra, data: d.valores, backgroundColor: d.colores }], {
        formato: (v) => v.toLocaleString("es-MX"),
        textos: d.valores.map((v) => v.toLocaleString("es-MX")),
        tooltip: { label: (i) => dias(i.raw), afterLabel: (i) => d.detalle[i.dataIndex] },
      });
    },
    apiladas(lienzo, d) {
      const totales = d.etiquetas.map((_, i) => d.series.reduce((suma, s) => suma + s.valores[i], 0));
      const ultima = totales.map((_, i) => d.series.findLastIndex((s) => s.valores[i] > 0));
      const series = d.series.map((s, n) => ({
        label: s.nombre, data: s.valores.map((v) => v || null), backgroundColor: s.color, maxBarThickness: 18,
        borderColor: "#fff", borderWidth: { right: 2 }, borderSkipped: false,
        borderRadius: (c) => (ultima[c.dataIndex] === n ? { topRight: 4, bottomRight: 4 } : 0),
      }));
      horizontales(lienzo, d.etiquetas, series, {
        apilada: true,
        formato: (v) => v.toLocaleString("es-MX"),
        textos: totales.map((v) => v.toLocaleString("es-MX")),
        tooltip: { label: (i) => ` ${i.dataset.label}: ${dias(i.raw)} (${pct((i.raw / totales[i.dataIndex]) * 100)})` },
      });
    },
    tendencia(lienzo, d) {
      lienzo.parentElement.style.height = "280px";
      const maximo = d.valores.indexOf(Math.max(...d.valores.map((v) => v ?? -1)));
      new Chart(lienzo, {
        type: "line",
        data: {
          labels: d.etiquetas,
          datasets: [{
            data: d.valores, borderColor: PRIMARY, borderWidth: 2, pointRadius: 4, pointHoverRadius: 6,
            pointBackgroundColor: PRIMARY, pointBorderColor: "#fff", pointBorderWidth: 2, clip: false,
          }],
        },
        plugins: [etiquetasDirectas],
        options: {
          layout: { padding: { top: 20, right: 12 } },
          interaction: { mode: "index", intersect: false },
          scales: {
            y: ejeValor((v) => `${v} %`),
            x: { border: { color: BORDER }, grid: { display: false }, ticks: { maxRotation: 0, autoSkipPadding: 12 } },
          },
          plugins: {
            etiquetasDirectas: { textos: d.valores.map(pct), soloMaximo: maximo },
            tooltip: { displayColors: false, callbacks: { label: (i) => pct(i.raw), afterLabel: (i) => d.detalle[i.dataIndex] } },
          },
        },
      });
    },
  };

  const leyendas = {
    tipos: (d) => d.etiquetas.map((e, i) => [e, d.colores[i]]),
    apiladas: (d) => d.series.map((s) => [s.nombre, s.color]),
  };
  document.querySelectorAll("[data-leyenda]").forEach((caja) => {
    leyendas[caja.dataset.leyenda](datos[caja.dataset.leyenda]).forEach(([nombre, tono]) => {
      const item = document.createElement("span"), punto = document.createElement("i");
      punto.className = "punto";
      punto.style.background = tono;
      item.append(punto, nombre);
      caja.append(item);
    });
  });

  document.fonts.ready.then(() => {
    document.querySelectorAll("[data-grafica]").forEach((l) => tipos[l.dataset.grafica](l, datos[l.dataset.grafica]));
  });
})();
