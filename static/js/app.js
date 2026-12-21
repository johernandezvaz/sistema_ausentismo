(() => {
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];

  // Menú móvil
  const menu = $("#menu"), sidebar = $("#sidebar");
  const abrirMenu = (abierto) => {
    sidebar.classList.toggle("abierto", abierto);
    menu.setAttribute("aria-expanded", abierto);
  };
  menu.addEventListener("click", (e) => { e.stopPropagation(); abrirMenu(!sidebar.classList.contains("abierto")); });
  document.addEventListener("click", (e) => { if (!sidebar.contains(e.target)) abrirMenu(false); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") abrirMenu(false); });

  // Filtros
  $$("[data-filtros]").forEach((form) => {
    $$("select", form).forEach((s) => s.addEventListener("change", () => form.requestSubmit()));
    const boton = $("[data-personalizado]", form), rango = $(".rango", form);
    boton?.addEventListener("click", () => {
      rango.hidden = !rango.hidden;
      boton.setAttribute("aria-expanded", !rango.hidden);
      if (!rango.hidden) $("input", rango).focus();
    });
  });

  // Gráfica | Tabla
  $$("[data-toggle]").forEach((grupo) => {
    const tarjeta = grupo.closest("[data-tarjeta]");
    grupo.addEventListener("click", (e) => {
      const boton = e.target.closest("button");
      if (!boton) return;
      $$("button", grupo).forEach((b) => b.setAttribute("aria-pressed", b === boton));
      $$("[data-panel]", tarjeta).forEach((p) => { p.hidden = p.dataset.panel !== boton.dataset.vista; });
    });
  });

  // Fila completa clicable
  document.addEventListener("click", (e) => {
    const fila = e.target.closest("tr[data-href]");
    if (fila && !e.target.closest("a, button") && !String(getSelection())) location.href = fila.dataset.href;
  });

  // Diálogos de confirmación
  document.addEventListener("click", (e) => {
    e.target.closest("[data-cerrar]")?.closest("dialog").close();
    const boton = e.target.closest("[data-dialogo]");
    if (!boton) return;
    const modal = document.getElementById(boton.dataset.dialogo);
    $("form", modal).action = boton.dataset.accion;
    $("[data-texto]", modal).textContent = boton.dataset.texto;
    modal.showModal();
  });

  // Avisos
  const programarCierre = (t) => setTimeout(() => { t.style.opacity = 0; setTimeout(() => t.remove(), 200); }, 4000);
  $$(".toast").forEach(programarCierre);
})();
