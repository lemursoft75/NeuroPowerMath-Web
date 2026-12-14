// Música de fondo: arranca cuando aparece la calculadora (al cerrar la cinemática)
// y se puede silenciar con el botón de la barra. La preferencia se recuerda.
// Suena por defecto: el toque de la portada «Iniciar» (js/intro.js) desbloquea el
// audio. Si no hubo portada (recarga en la misma sesión) y el navegador lo bloquea,
// la música empieza con el primer toque en la página.

const CLAVE = "npm-musica";
const VOLUMEN = 0.55;
const ICONO_ON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M11 5 6 9H3v6h3l5 4z"/><path d="M15.5 8.5a5 5 0 0 1 0 7M18.5 5.5a9 9 0 0 1 0 13"/></svg>';
const ICONO_OFF = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M11 5 6 9H3v6h3l5 4z"/><path d="m16 9 6 6M22 9l-6 6"/></svg>';

export function iniciarMusica(boton) {
  if (!boton) return;
  // Si hubo portada, se usa el audio que ya desbloqueó el toque de «Iniciar»
  const audio = window.npmMusica || new Audio();
  audio.loop = true;
  audio.preload = "none";
  audio.volume = VOLUMEN;
  let fuenteLista = Boolean(audio.src);
  let quiereSonar = false;          // la calculadora ya está visible
  const activada = () => localStorage.getItem(CLAVE) !== "no";

  function pintar() {
    const sonando = !audio.paused;
    boton.innerHTML = activada() ? ICONO_ON : ICONO_OFF;
    boton.setAttribute("aria-pressed", String(activada()));
    boton.title = activada() ? "Silenciar la música" : "Activar la música";
    boton.setAttribute("aria-label", boton.title);
    boton.classList.toggle("sonando", sonando);
  }

  function tocar() {
    if (!activada() || !quiereSonar || document.hidden) return;
    if (!fuenteLista) { audio.src = "assets/musica.mp3"; fuenteLista = true; }
    audio.dataset.sonando = "1";   // que el desbloqueo de la portada no la pause
    audio.muted = false;
    audio.play().then(pintar).catch(() => esperarGesto());
  }

  // Sin gesto previo el navegador bloquea el audio: se reintenta en el primer toque
  let esperando = false;
  function esperarGesto() {
    if (esperando) return;
    esperando = true;
    const intento = (e) => {
      if (e.target.closest?.("#boton-musica")) return;  // ese botón ya decide por sí mismo
      for (const t of ["pointerdown", "keydown"]) document.removeEventListener(t, intento, true);
      esperando = false;
      tocar();
    };
    for (const t of ["pointerdown", "keydown"]) document.addEventListener(t, intento, true);
  }

  boton.addEventListener("click", () => {
    if (activada()) {
      localStorage.setItem(CLAVE, "no");
      delete audio.dataset.sonando;
      audio.pause();
    } else {
      localStorage.removeItem(CLAVE);
      quiereSonar = true;
      tocar();
    }
    pintar();
  });
  audio.addEventListener("play", pintar);
  audio.addEventListener("pause", pintar);

  // En segundo plano no suena; al volver, sigue donde iba
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) { delete audio.dataset.sonando; audio.pause(); }
    else tocar();
  });

  // Un toque durante la cinemática (p. ej. «Saltar») cuenta como gesto: la música
  // arranca en ese mismo instante, cuando aparece la calculadora.
  // Para «Salir»: detiene la música sin cambiar la preferencia guardada
  window.npmMusicaControl = { detener() { quiereSonar = false; delete audio.dataset.sonando; audio.pause(); } };

  const empezar = () => { quiereSonar = true; tocar(); };
  if (document.querySelector("#intro:not(.saliendo)")) window.addEventListener("npm-intro-cerrada", empezar, { once: true });
  else empezar();
  pintar();
}
