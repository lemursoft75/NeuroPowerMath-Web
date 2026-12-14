// Portada «INICIAR», cinemática de bienvenida y desbloqueo del sonido.
//
// Los navegadores (Safari en iPhone sobre todo) no dejan sonar audio hasta que
// la persona toca la página. Por eso cada sesión empieza con una portada: ese
// toque arranca la cinemática con sonido y deja lista la música de fondo, que
// queda activada por defecto (se puede silenciar con el botón 🔊 de la barra).
//
// La cinemática se omite si ya se vio en esta pestaña, si el sistema pide reducir
// movimiento, en enlaces compartidos con datos o si se marcó «No volver a mostrar».
(() => {
  const CLAVE_SESION = "npm-intro-vista";
  const reducir = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  const enlaceConDatos = location.hash.includes("?");
  const yaVista = sessionStorage.getItem(CLAVE_SESION);
  const conVideo = !yaVista && localStorage.getItem("npm-intro") !== "no" && !reducir && !enlaceConDatos;
  const conMusica = localStorage.getItem("npm-musica") !== "no";
  if (yaVista || (!conVideo && !conMusica)) return;

  // Elemento de audio compartido con js/musica.js: se desbloquea con el toque de la portada
  const musica = new Audio();
  musica.loop = true;
  musica.preload = "none";
  window.npmMusica = musica;

  const capa = document.createElement("div");
  capa.id = "intro";
  capa.setAttribute("role", "dialog");
  capa.setAttribute("aria-label", "Neuro Power Math by Xibalba Tech");
  capa.innerHTML = `
    <div class="intro-portada">
      <img src="assets/logo-192.jpg" alt="" width="132" height="132">
      <p class="intro-titulo">Neuro Power Math</p>
      <p class="intro-sub">by Xibalba Tech</p>
      <button type="button" class="intro-iniciar">▶ Iniciar</button>
      <p class="intro-nota">${conMusica ? "Con sonido · lo silencias con 🔊 cuando quieras" : "Sonido desactivado"}</p>
    </div>
    ${conVideo ? `<video playsinline preload="auto" poster="assets/intro-poster.jpg" hidden>
      <source src="assets/intro.mp4" type="video/mp4"></video>
    <div class="intro-controles" hidden>
      <button type="button" class="intro-sonido" hidden>🔊 Activar sonido</button>
      <button type="button" class="intro-saltar">Saltar ›</button>
    </div>
    <label class="intro-nunca" hidden><input type="checkbox"> No volver a mostrar</label>` : ""}`;

  const portada = capa.querySelector(".intro-portada");
  const video = capa.querySelector("video");
  const controles = capa.querySelector(".intro-controles");
  const sonido = capa.querySelector(".intro-sonido");
  const nunca = capa.querySelector(".intro-nunca");
  let fase = "portada";

  function cerrar() {
    if (fase === "cerrada") return;
    fase = "cerrada";
    sessionStorage.setItem(CLAVE_SESION, "1");
    if (nunca?.querySelector("input").checked) localStorage.setItem("npm-intro", "no");
    document.removeEventListener("keydown", teclas);
    // Aviso síncrono para js/musica.js: la calculadora ya está a la vista
    window.dispatchEvent(new Event("npm-intro-cerrada"));
    capa.classList.add("saliendo");
    setTimeout(() => { video?.pause(); capa.remove(); document.getElementById("contenido")?.focus({ preventScroll: true }); }, 450);
  }

  function desbloquearMusica() {
    if (!conMusica) return;
    // play() dentro del toque: a partir de aquí el navegador deja sonar este audio
    musica.src = "assets/musica.mp3";
    musica.muted = true;
    musica.play().then(() => { if (!musica.dataset.sonando) musica.pause(); musica.muted = false; })
      .catch(() => { musica.muted = false; });
  }

  function iniciar() {
    if (fase !== "portada") return;
    desbloquearMusica();
    if (!video) return cerrar();
    fase = "video";
    portada.hidden = true;
    video.hidden = false;
    controles.hidden = false;
    nunca.hidden = false;
    video.muted = false;
    video.play().catch(() => {
      video.muted = true;
      sonido.hidden = false;
      video.play().catch(cerrar);
    });
    // Si el video no arranca en 4 s (red lenta, ahorro de energía), no se bloquea la app
    const respaldo = setTimeout(() => { if (video.currentTime === 0) cerrar(); }, 4000);
    video.addEventListener("playing", () => clearTimeout(respaldo), { once: true });
  }

  function teclas(e) {
    if (!["Escape", "Enter", " "].includes(e.key)) return;
    e.preventDefault();
    if (fase === "portada" && e.key !== "Escape") iniciar();
    else cerrar();
  }

  capa.querySelector(".intro-iniciar").addEventListener("click", iniciar);
  if (video) {
    capa.querySelector(".intro-saltar").addEventListener("click", cerrar);
    sonido.addEventListener("click", () => { video.muted = false; sonido.hidden = true; video.play().catch(() => {}); });
    video.addEventListener("ended", cerrar);
    video.addEventListener("error", cerrar);
  }
  document.addEventListener("keydown", teclas);

  const mostrar = () => { document.body.prepend(capa); capa.querySelector(".intro-iniciar").focus(); };
  if (document.body) mostrar();
  else document.addEventListener("DOMContentLoaded", mostrar, { once: true });
})();
