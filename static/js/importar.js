(() => {
  const form = document.getElementById("importar"), zona = document.getElementById("zona");
  const archivo = form.elements.archivo, validar = form.elements.solo_validar, boton = form.querySelector(".btn-primary");
  const nombre = document.getElementById("nombre-archivo"), textoInicial = nombre.textContent;

  const limpiar = () => ["resultado", "errores-archivo"].forEach((id) => document.getElementById(id).replaceChildren());
  const mostrarNombre = () => { nombre.textContent = archivo.files[0]?.name || textoInicial; };
  const rotular = () => { boton.textContent = validar.checked ? "Validar archivo" : "Importar"; };

  archivo.addEventListener("change", () => { mostrarNombre(); limpiar(); });
  validar.addEventListener("change", rotular);
  form.querySelectorAll("[name=clase]").forEach((r) => r.addEventListener("change", () => {
    document.getElementById("plantilla").href = r.dataset.plantilla;
    document.getElementById("campo-ingreso").hidden = r.value !== "empleados";
    limpiar();
  }));
  ["dragenter", "dragover"].forEach((t) => zona.addEventListener(t, (e) => { e.preventDefault(); zona.classList.add("activa"); }));
  ["dragleave", "drop"].forEach((t) => zona.addEventListener(t, (e) => { e.preventDefault(); zona.classList.remove("activa"); }));
  zona.addEventListener("drop", (e) => {
    if (!e.dataTransfer.files.length) return;
    archivo.files = e.dataTransfer.files;
    mostrarNombre();
    limpiar();
  });

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const datos = new FormData(form);
    boton.disabled = true;
    boton.textContent = "Procesando…";
    limpiar();
    try {
      const r = await fetch(form.action, { method: "POST", body: datos });
      if (!r.ok) throw new Error(r.status);
      const pagina = new DOMParser().parseFromString(await r.text(), "text/html");
      ["resultado", "errores-archivo"].forEach((id) => {
        document.getElementById(id).replaceChildren(...pagina.getElementById(id).childNodes);
      });
    } catch {
      document.getElementById("errores-archivo").textContent =
        "No se pudo procesar el archivo. Si lo modificaste después de elegirlo, selecciónalo de nuevo.";
    } finally {
      boton.disabled = false;
      rotular();
    }
  });
  rotular();
})();
