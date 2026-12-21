(() => {
  const form = document.getElementById("form-incidencia");
  const empleado = form.elements.empleado, inicio = form.elements.fecha_inicio, fin = form.elements.fecha_fin;
  const texto = document.getElementById("buscar-empleado"), lista = document.getElementById("lista-empleados");
  const equivale = document.getElementById("equivale");
  const url = texto.parentElement.dataset.url;
  let activo = -1, espera, busqueda = 0, consulta = 0;

  const contar = async () => {
    const n = ++consulta;
    equivale.classList.remove("aviso");
    if (!empleado.value || !inicio.value || !fin.value) {
      equivale.textContent = "Elige empleado y fechas para ver los días laborables.";
      return;
    }
    const datos = new URLSearchParams({ empleado: empleado.value, inicio: inicio.value, fin: fin.value, incidencia: form.dataset.incidencia });
    try {
      const r = await (await fetch(`${form.dataset.dias}?${datos}`)).json();
      if (n !== consulta) return;
      equivale.classList.toggle("aviso", Boolean(r.error));
      if (r.dias == null) equivale.textContent = r.error || "Revisa las fechas.";
      else {
        const b = document.createElement("b"), s = r.dias === 1 ? "" : "s";
        b.textContent = `${r.dias} día${s} laborable${s}`;
        equivale.replaceChildren("Equivale a ", b);
      }
    } catch {
      if (n === consulta) equivale.textContent = "No se pudieron calcular los días; se validarán al guardar.";
    }
  };
  inicio.addEventListener("change", () => {
    if (!fin.value || fin.value < inicio.value) fin.value = inicio.value;
    contar();
  });
  fin.addEventListener("change", contar);

  const cerrar = () => {
    busqueda++;
    lista.hidden = true;
    activo = -1;
    texto.setAttribute("aria-expanded", "false");
    texto.removeAttribute("aria-activedescendant");
  };
  const elegir = (li) => {
    empleado.value = li.dataset.id;
    texto.value = li.dataset.texto;
    texto.setCustomValidity("");
    cerrar();
    contar();
  };
  const opcion = (e, i) => {
    const li = document.createElement("li"), detalle = document.createElement("small");
    li.id = `empleado-${i}`;
    li.textContent = e.texto;
    Object.assign(li.dataset, { id: e.id, texto: e.texto });
    li.setAttribute("role", "option");
    detalle.textContent = e.detalle;
    li.append(detalle);
    return li;
  };
  const buscar = async () => {
    const n = ++busqueda;
    const r = await (await fetch(`${url}?${new URLSearchParams({ q: texto.value })}`)).json();
    if (n !== busqueda) return;
    activo = -1;
    lista.replaceChildren(...r.resultados.map(opcion));
    if (!r.resultados.length) {
      const li = document.createElement("li");
      li.className = "vacio";
      li.textContent = "Sin coincidencias";
      lista.append(li);
    }
    lista.hidden = false;
    texto.setAttribute("aria-expanded", "true");
  };
  texto.addEventListener("input", () => {
    empleado.value = "";
    texto.setCustomValidity("Elige un empleado de la lista.");
    contar();
    clearTimeout(espera);
    espera = setTimeout(buscar, 200);
  });
  texto.addEventListener("focus", () => { if (!empleado.value) buscar(); });
  texto.addEventListener("blur", cerrar);
  lista.addEventListener("mousedown", (e) => {
    e.preventDefault();
    const li = e.target.closest("[data-id]");
    if (li) elegir(li);
  });
  texto.addEventListener("keydown", (e) => {
    const opciones = [...lista.querySelectorAll("[data-id]")];
    if (e.key === "Escape") return cerrar();
    if (lista.hidden || !opciones.length) return;
    if (e.key === "Enter") {
      e.preventDefault();
      elegir(opciones[Math.max(activo, 0)]);
    } else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      const paso = e.key === "ArrowDown" ? 1 : -1;
      activo = activo < 0 && paso < 0 ? opciones.length - 1 : (activo + paso + opciones.length) % opciones.length;
      opciones.forEach((o, i) => o.setAttribute("aria-selected", i === activo));
      opciones[activo].scrollIntoView({ block: "nearest" });
      texto.setAttribute("aria-activedescendant", opciones[activo].id);
    }
  });
  contar();
})();
