// Tutorial guiado del dashboard. Los pasos y sus textos vienen del servidor (asistencia/tutorial.py).
(() => {
  const fuente = document.getElementById("datos-tutorial");
  const config = document.getElementById("tutorial");
  if (!fuente || !config) return;
  const datos = JSON.parse(fuente.textContent);

  const $ = (s, r = document) => r.querySelector(s);
  const sidebar = $("#sidebar"), menuBtn = $("#menu");
  const esMovil = () => matchMedia("(max-width: 639px)").matches;
  const sprite = ($("svg.icono use")?.getAttribute("href") || "").split("#")[0];
  const icono = (nombre) => `<svg class="icono" aria-hidden="true"><use href="${sprite}#${nombre}"></use></svg>`;

  const elementos = (paso) =>
    paso.ancla ? [...document.querySelectorAll(`[data-tour="${paso.ancla}"]`)].filter((el) => !el.closest("[hidden]")) : [];

  let pasos = [], actual = 0, capa = null, foco = null, dialogo = null, previo = null, menuAbiertoPorTour = false;

  // Menú lateral en móvil: se abre solo para los pasos del menú
  const abrirMenu = (abierto) => {
    if (!esMovil()) return;
    if (abierto && !sidebar.classList.contains("abierto")) menuAbiertoPorTour = true;
    if (!abierto && !menuAbiertoPorTour) return;
    sidebar.classList.toggle("abierto", abierto);
    menuBtn.setAttribute("aria-expanded", abierto);
    if (!abierto) menuAbiertoPorTour = false;
  };

  const construir = () => {
    capa = document.createElement("div");
    capa.className = "tour";
    capa.innerHTML = `
      <div class="tour-foco" aria-hidden="true"></div>
      <div class="tour-dialogo" role="dialog" aria-modal="true" aria-labelledby="tour-titulo" aria-describedby="tour-texto">
        <div class="tour-cabecera">
          <span class="caption" id="tour-paso"></span>
          <button class="btn btn-ghost tour-cerrar" type="button" data-omitir aria-label="Omitir tutorial">${icono("x")}</button>
        </div>
        <h2 id="tour-titulo"></h2>
        <p id="tour-texto"></p>
        <div class="acciones">
          <button class="btn btn-ghost" type="button" data-omitir>Omitir</button>
          <span class="tour-espacio"></span>
          <button class="btn btn-outlined" type="button" data-anterior>Anterior</button>
          <button class="btn btn-primary" type="button" data-siguiente></button>
        </div>
      </div>`;
    foco = $(".tour-foco", capa);
    dialogo = $(".tour-dialogo", capa);
    // Que los clics del tour no cierren el menú (app.js lo cierra con clics fuera del sidebar)
    capa.addEventListener("click", (e) => {
      e.stopPropagation();
      if (e.target.closest("[data-omitir]")) terminar();
      else if (e.target.closest("[data-anterior]")) mostrar(actual - 1);
      else if (e.target.closest("[data-siguiente]")) actual === pasos.length - 1 ? terminar() : mostrar(actual + 1);
    });
    document.body.append(capa);
  };

  const rectangulo = (paso) => {
    const lista = elementos(paso);
    const rects = (paso.todos ? lista : lista.slice(0, 1)).map((el) => el.getBoundingClientRect()).filter((r) => r.width || r.height);
    if (!rects.length) return null;
    const m = 6;
    const top = Math.min(...rects.map((r) => r.top)) - m, left = Math.min(...rects.map((r) => r.left)) - m;
    const bottom = Math.max(...rects.map((r) => r.bottom)) + m, right = Math.max(...rects.map((r) => r.right)) + m;
    return { top, left, bottom, right, width: right - left, height: bottom - top };
  };

  const limitar = (v, min, max) => Math.max(min, Math.min(v, max));

  const posicionar = () => {
    if (!capa) return;
    const paso = pasos[actual];
    const r = rectangulo(paso);
    const vw = innerWidth, vh = innerHeight, borde = 16, sep = 12;
    const w = dialogo.offsetWidth, h = dialogo.offsetHeight;
    capa.classList.toggle("sin-foco", !r);
    if (!r) {
      Object.assign(dialogo.style, { left: `${(vw - w) / 2}px`, top: `${Math.max(borde, (vh - h) / 2)}px` });
      return;
    }
    Object.assign(foco.style, { top: `${r.top}px`, left: `${r.left}px`, width: `${r.width}px`, height: `${r.height}px` });
    let left, top;
    if (paso.menu && r.right + sep + w <= vw - borde) {
      left = r.right + sep;
      top = r.top + r.height / 2 - h / 2;
    } else if (r.bottom + sep + h <= vh - borde) {
      left = r.left;
      top = r.bottom + sep;
    } else if (r.top - sep - h >= borde) {
      left = r.left;
      top = r.top - sep - h;
    } else {
      left = r.left;
      top = vh - h - borde;
    }
    Object.assign(dialogo.style, {
      left: `${limitar(left, borde, vw - w - borde)}px`,
      top: `${limitar(top, borde, vh - h - borde)}px`,
    });
  };

  const mostrar = (i) => {
    actual = limitar(i, 0, pasos.length - 1);
    const paso = pasos[actual];
    abrirMenu(Boolean(paso.menu));
    $("#tour-paso", capa).textContent = `Paso ${actual + 1} de ${pasos.length}`;
    $("#tour-titulo", capa).textContent = paso.titulo;
    $("#tour-texto", capa).textContent = paso.texto;
    $("[data-anterior]", capa).hidden = actual === 0;
    const siguiente = $("[data-siguiente]", capa);
    siguiente.textContent = actual === pasos.length - 1 ? "Terminar" : "Siguiente";
    elementos(paso)[0]?.scrollIntoView({ block: "center", inline: "nearest" });
    posicionar();
    // El menú móvil se desliza en .2s: se recoloca al terminar
    setTimeout(posicionar, 250);
    siguiente.focus();
  };

  const alTeclear = (e) => {
    if (!capa) return;
    if (e.key === "Escape") {
      e.preventDefault();
      terminar();
    } else if (e.key === "Tab") {
      // El foco se queda dentro del diálogo
      const botones = [...dialogo.querySelectorAll("button:not([hidden])")];
      const primero = botones[0], ultimo = botones[botones.length - 1];
      if (e.shiftKey && document.activeElement === primero) { e.preventDefault(); ultimo.focus(); }
      else if (!e.shiftKey && document.activeElement === ultimo) { e.preventDefault(); primero.focus(); }
      else if (!dialogo.contains(document.activeElement)) { e.preventDefault(); primero.focus(); }
    }
  };

  const avisar = (texto) => {
    const toast = document.createElement("div");
    toast.className = "toast";
    toast.innerHTML = icono("circle-alert");
    toast.append(texto);
    $("#toasts")?.append(toast);
    setTimeout(() => toast.remove(), 5000);
  };

  const marcarVisto = async () => {
    try {
      const r = await fetch(config.dataset.url, {
        method: "POST",
        headers: { "X-CSRFToken": config.dataset.csrf, Accept: "application/json" },
        credentials: "same-origin",
      });
      if (!r.ok) {
        // p. ej. el 403 en JSON del middleware de contraseña temporal
        const d = await r.json().catch(() => ({}));
        avisar(d.error || "No se pudo guardar el avance del tutorial.");
      }
    } catch {
      avisar("No se pudo guardar el avance del tutorial.");
    }
  };

  const terminar = () => {
    if (!capa) return;
    capa.remove();
    capa = null;
    removeEventListener("keydown", alTeclear, true);
    removeEventListener("resize", posicionar);
    removeEventListener("scroll", posicionar, true);
    abrirMenu(false);
    previo?.focus?.();
    marcarVisto();
  };

  const iniciar = () => {
    if (capa) return;
    // Pasos cuyo elemento no está en la página (permisos o datos vacíos) se saltan
    pasos = datos.pasos.filter((p) => !p.ancla || elementos(p).length);
    if (!pasos.length) return;
    previo = document.activeElement;
    // Si el menú móvil ya estaba abierto, se cierra: el tour lo abre solo en los pasos del menú
    if (esMovil()) {
      sidebar.classList.remove("abierto");
      menuBtn.setAttribute("aria-expanded", false);
    }
    construir();
    addEventListener("keydown", alTeclear, true);
    addEventListener("resize", posicionar);
    addEventListener("scroll", posicionar, true);
    mostrar(0);
  };

  $("[data-ver-tutorial]")?.addEventListener("click", (e) => {
    e.preventDefault();
    iniciar();
  });

  const url = new URL(location.href);
  if (url.searchParams.has("tutorial")) {
    url.searchParams.delete("tutorial");
    history.replaceState(null, "", url);
  }
  if (datos.abrir) requestAnimationFrame(iniciar);
})();
