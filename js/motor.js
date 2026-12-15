// Comunicación con el worker de Python, con límite de tiempo por cálculo.
import { TIEMPO_MAXIMO_MS } from "./config.js?v=1.5.4";

export class Motor {
  constructor({ alProgreso, alListo, alFallo }) {
    this.alProgreso = alProgreso;
    this.alListo = alListo;
    this.alFallo = alFallo;
    this.siguienteId = 1;
    this.pendientes = new Map();
    this.listo = false;
    this.ocupado = 0;
    this.crearWorker();
  }

  crearWorker() {
    this.listo = false;
    this.worker = new Worker(new URL("./worker.js?v=1.5.4", import.meta.url), { type: "module" });
    this.worker.onmessage = (e) => this.recibir(e.data);
    this.worker.onerror = (e) => {
      this.alFallo?.(e.message || "No se pudo iniciar el motor de cálculo.");
    };
  }

  recibir(mensaje) {
    if (mensaje.tipo === "progreso") return this.alProgreso?.(mensaje.texto);
    if (mensaje.tipo === "listo") {
      this.listo = true;
      return this.alListo?.();
    }
    if (mensaje.tipo === "fallo") return this.alFallo?.(mensaje.texto);
    const pendiente = this.pendientes.get(mensaje.id);
    if (!pendiente) return;
    clearTimeout(pendiente.temporizador);
    this.pendientes.delete(mensaje.id);
    this.ocupado -= 1;
    pendiente.resolver(mensaje.resultado);
  }

  ejecutar(op, datos, tiempoMaximo = TIEMPO_MAXIMO_MS) {
    const id = this.siguienteId++;
    this.ocupado += 1;
    return new Promise((resolver) => {
      const temporizador = setTimeout(() => this.cancelar(
        `El cálculo tardó más de ${Math.round(tiempoMaximo / 1000)} s y se detuvo. ` +
        "Prueba simplificar la expresión o dividir el problema."), tiempoMaximo);
      this.pendientes.set(id, { resolver, temporizador });
      this.worker.postMessage({ id, op, datos });
    });
  }

  // Detiene cualquier cálculo en curso reiniciando el worker.
  cancelar(mensaje = "Cálculo cancelado.") {
    this.worker.terminate();
    for (const [, pendiente] of this.pendientes) {
      clearTimeout(pendiente.temporizador);
      pendiente.resolver({ ok: false, error: mensaje, cancelado: true });
    }
    this.pendientes.clear();
    this.ocupado = 0;
    this.crearWorker();
  }
}
