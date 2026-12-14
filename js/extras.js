// Festejo al tener un resultado y opción «Salir».

const SIN_MOVIMIENTO = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

/** Recuadro con el video de festejo en la esquina superior derecha (se cierra solo al terminar). */
export function festejar() {
  if (SIN_MOVIMIENTO || localStorage.getItem("npm-festejo") === "no") return;
  let caja = document.getElementById("festejo");
  if (!caja) {
    caja = document.createElement("aside");
    caja.id = "festejo";
    caja.setAttribute("aria-label", "Resultado listo");
    caja.innerHTML = `
      <video muted playsinline preload="auto" aria-hidden="true">
        <source src="assets/festejo.mp4" type="video/mp4">
        <source src="assets/festejo.webm" type="video/webm">
      </video>
      <span class="festejo-etiqueta">Resultado listo</span>
      <button type="button" class="festejo-cerrar" aria-label="Cerrar">✕</button>`;
    document.body.append(caja);
    const video = caja.querySelector("video");
    const ocultar = () => { caja.classList.remove("visible"); video.pause(); };
    caja.querySelector(".festejo-cerrar").addEventListener("click", ocultar);
    video.addEventListener("ended", ocultar);
    video.addEventListener("error", ocultar, true);
  }
  const video = caja.querySelector("video");
  video.currentTime = 0;
  // Se muestra cuando ya hay imagen, para que no aparezca un recuadro vacío
  const mostrar = () => caja.classList.add("visible");
  video.play().then(mostrar).catch(() => caja.classList.remove("visible"));
}

/** Quita el recuadro de festejo (al pulsar Limpiar, elegir un ejemplo o cambiar de herramienta). */
export function ocultarFestejo() {
  const caja = document.getElementById("festejo");
  if (!caja) return;
  caja.classList.remove("visible");
  caja.querySelector("video")?.pause();
}

/** «Salir»: detiene la música, cierra la sesión y muestra la pantalla de despedida. */
export function salir() {
  window.npmMusicaControl?.detener();
  document.getElementById("festejo")?.remove();
  sessionStorage.removeItem("npm-intro-vista");   // al volver, aparece otra vez la portada
  document.body.classList.remove("menu-abierto");
  const salida = document.createElement("div");
  salida.id = "salida";
  salida.setAttribute("role", "dialog");
  salida.setAttribute("aria-label", "Sesión finalizada");
  salida.innerHTML = `
    <div class="intro-portada">
      <img src="assets/logo-192.jpg" alt="" width="132" height="132">
      <p class="intro-titulo">Sesión finalizada</p>
      <p class="intro-sub">Gracias por usar Neuro Power Math</p>
      <button type="button" class="intro-iniciar">↻ Volver a entrar</button>
      <p class="intro-nota">Ya puedes cerrar esta pestaña.</p>
    </div>`;
  salida.querySelector("button").addEventListener("click", () => location.reload());
  document.body.append(salida);
  salida.querySelector("button").focus();
  // Si la app se abrió desde otra ventana (o instalada), el navegador permite cerrarla
  window.close();
}
