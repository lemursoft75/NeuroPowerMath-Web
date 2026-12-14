// Cinemática de bienvenida (Xibalba Tech).
// Se muestra una vez por sesión mientras el motor de Python carga en segundo plano.
// No se muestra si: ya se vio en esta pestaña, el sistema pide reducir movimiento,
// se abrió un enlace compartido con datos, o la persona eligió no volver a verla.
(() => {
  const CLAVE_SESION = "npm-intro-vista";
  const CLAVE_NUNCA = "npm-intro";
  const reducir = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  const enlaceConDatos = location.hash.includes("?");
  if (sessionStorage.getItem(CLAVE_SESION) || localStorage.getItem(CLAVE_NUNCA) === "no" || reducir || enlaceConDatos) return;

  const capa = document.createElement("div");
  capa.id = "intro";
  capa.setAttribute("role", "dialog");
  capa.setAttribute("aria-label", "Presentación de Xibalba Tech");
  capa.innerHTML = `
    <video playsinline preload="auto" poster="assets/intro-poster.jpg">
      <source src="assets/intro.mp4" type="video/mp4">
    </video>
    <div class="intro-controles">
      <button type="button" class="intro-sonido" hidden>🔊 Activar sonido</button>
      <button type="button" class="intro-saltar">Saltar ›</button>
    </div>
    <label class="intro-nunca"><input type="checkbox"> No volver a mostrar</label>`;

  const video = capa.querySelector("video");
  const sonido = capa.querySelector(".intro-sonido");
  const nunca = capa.querySelector(".intro-nunca input");
  let cerrada = false;

  function cerrar() {
    if (cerrada) return;
    cerrada = true;
    sessionStorage.setItem(CLAVE_SESION, "1");
    // Aviso síncrono: si se cerró con un toque, la música puede empezar dentro de ese gesto
    window.dispatchEvent(new Event("npm-intro-cerrada"));
    if (nunca.checked) localStorage.setItem(CLAVE_NUNCA, "no");
    document.removeEventListener("keydown", teclas);
    capa.classList.add("saliendo");
    setTimeout(() => { video.pause(); capa.remove(); document.getElementById("contenido")?.focus({ preventScroll: true }); }, 450);
  }
  function teclas(e) { if (e.key === "Escape" || e.key === "Enter" || e.key === " ") { e.preventDefault(); cerrar(); } }

  capa.querySelector(".intro-saltar").addEventListener("click", cerrar);
  sonido.addEventListener("click", () => { video.muted = false; video.volume = 1; sonido.hidden = true; video.play().catch(() => {}); });
  video.addEventListener("ended", cerrar);
  video.addEventListener("error", cerrar);
  document.addEventListener("keydown", teclas);
  // Si el video no arranca en 4 s (red lenta, modo de ahorro de energía), no se bloquea la app
  const respaldo = setTimeout(() => { if (video.currentTime === 0) cerrar(); }, 4000);
  video.addEventListener("playing", () => clearTimeout(respaldo), { once: true });

  function arrancar() {
    document.body.prepend(capa);
    // Con sonido si el navegador lo permite; si no, en silencio con botón para activarlo
    video.muted = false;
    video.play().catch(() => {
      video.muted = true;
      sonido.hidden = false;
      video.play().catch(cerrar);
    });
  }
  if (document.body) arrancar();
  else document.addEventListener("DOMContentLoaded", arrancar, { once: true });
})();
