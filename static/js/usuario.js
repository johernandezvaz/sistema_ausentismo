(() => {
  const rol = document.getElementById("id_rol"), deptos = document.getElementById("departamentos");
  const mostrar = () => { deptos.hidden = rol.value !== "supervisor"; };
  rol.addEventListener("change", mostrar);
  mostrar();
})();
