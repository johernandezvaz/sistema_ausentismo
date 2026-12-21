(() => {
  const elegir = document.getElementById("elegir"), form = document.getElementById("captura");
  let pendiente = false;

  elegir?.addEventListener("change", () => { if (elegir.reportValidity()) elegir.submit(); });
  if (!form) return;

  const filas = [...form.querySelectorAll("[data-fila]")];
  const bloqueadas = form.querySelectorAll("[data-ausente]").length;
  const contador = document.getElementById("contador"), aviso = document.getElementById("pendiente");

  const pintar = (fila) => {
    const select = fila.querySelector("select"), opcion = select.selectedOptions[0], chip = fila.querySelector(".chip-actual");
    const marcada = Boolean(select.value);
    fila.classList.toggle("marcada", marcada);
    chip.hidden = !marcada;
    chip.querySelector("span").textContent = opcion.textContent;
    chip.querySelector("i").style.background = opcion.dataset.color || "";
    fila.querySelector("input[type=text]").hidden = !marcada;
  };
  const contar = () => {
    const n = bloqueadas + filas.filter((f) => f.querySelector("select").value).length;
    contador.textContent = `${n} ausencia${n === 1 ? "" : "s"} marcada${n === 1 ? "" : "s"}`;
  };

  filas.forEach(pintar);
  contar();
  form.addEventListener("input", (e) => {
    pendiente = true;
    aviso.hidden = false;
    const fila = e.target.closest("[data-fila]");
    if (e.target.matches("select")) { pintar(fila); contar(); }
  });
  form.addEventListener("submit", () => { pendiente = false; });
  addEventListener("beforeunload", (e) => { if (pendiente) e.preventDefault(); });
})();
