"""Módulos de ingeniería y economía.

Cada módulo se registra en ``MODULOS`` con sus campos; la interfaz web lee
ese registro para dibujar los formularios, así la definición vive en un solo
lugar y está cubierta por las pruebas.

Cada función devuelve ``{"formulas": [latex], "resultados": [...], "avisos": [...]}``.
"""

import math

import sympy as sp

from . import electrica
from .parser import parsear

# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------


def formato(v, cifras=6):
    """Número legible: 6 cifras significativas y separador de miles."""
    if v is None:
        return "—"
    if isinstance(v, str):
        return v
    if abs(v) < 1e-12:  # ruido de punto flotante (p. ej. VPN = -1.4e-14)
        return "0"
    if not math.isfinite(v):
        return "∞" if v > 0 else "−∞"
    if 1e-4 <= abs(v) < 1e12:
        decimales = max(0, cifras - 1 - int(math.floor(math.log10(abs(v)))))
        texto = f"{round(v, decimales):,.{decimales}f}"
        if "." in texto:
            texto = texto.rstrip("0").rstrip(".")
        return texto
    return f"{v:.{cifras - 1}e}"


def _r(etiqueta, valor, unidad=""):
    return {"etiqueta": etiqueta, "valor": formato(valor), "unidad": unidad}


def _salida(formulas, resultados, avisos=()):
    return {"formulas": list(formulas), "resultados": list(resultados), "avisos": list(avisos)}


def numero(texto, nombre, minimo=None, positivo=False, opcional=False):
    texto = str(texto if texto is not None else "").strip().replace(" ", "")
    if "," in texto:
        raise ValueError(f"«{nombre}»: usa punto decimal (12.5) y sin separador de miles.")
    if texto == "":
        if opcional:
            return None
        raise ValueError(f"Falta el valor de «{nombre}».")
    try:
        v = float(texto)
    except ValueError:
        raise ValueError(f"«{nombre}» debe ser un número (recibí '{texto}').") from None
    if not math.isfinite(v):
        raise ValueError(f"«{nombre}» debe ser un número finito.")
    if positivo and v <= 0:
        raise ValueError(f"«{nombre}» debe ser mayor que cero.")
    if minimo is not None and v < minimo:
        raise ValueError(f"«{nombre}» debe ser al menos {minimo}.")
    return v


def lista_numeros(texto, nombre, positivos=False):
    partes = [p.strip() for p in str(texto).replace(";", ",").split(",") if p.strip()]
    if not partes:
        raise ValueError(f"Escribe los valores de «{nombre}» separados por comas.")
    return [numero(p, nombre, positivo=positivos) for p in partes]


# ---------------------------------------------------------------------------
# Eléctrica
# ---------------------------------------------------------------------------


def resistencias(valores, modo="serie"):
    rs = lista_numeros(valores, "resistencias", positivos=True)
    if modo == "serie":
        total = sum(rs)
        formula = r"R_{eq} = R_1 + R_2 + \cdots + R_n"
    else:
        total = 1 / sum(1 / r for r in rs)
        formula = r"\frac{1}{R_{eq}} = \frac{1}{R_1} + \frac{1}{R_2} + \cdots + \frac{1}{R_n}"
    return _salida([formula], [_r("Resistencia equivalente", total, "Ω")])


def ley_ohm(voltaje="", corriente="", resistencia=""):
    v = numero(voltaje, "voltaje", opcional=True)
    i = numero(corriente, "corriente", opcional=True)
    r = numero(resistencia, "resistencia", opcional=True, positivo=True)
    vacios = [x is None for x in (v, i, r)].count(True)
    if vacios != 1:
        raise ValueError("Llena exactamente dos campos y deja vacío el que quieres calcular.")
    if v is None:
        v = i * r
    elif i is None:
        i = v / r
    else:
        if i == 0:
            raise ValueError("Con corriente 0 la resistencia no está definida.")
        r = v / i
    return _salida(
        [r"V = I\,R", r"P = V\,I = I^2 R"],
        [_r("Voltaje", v, "V"), _r("Corriente", i, "A"), _r("Resistencia", r, "Ω"),
         _r("Potencia disipada", v * i, "W")])


def conversion_y_delta(modo, r1, r2, r3):
    valores = [numero(x, n, positivo=True) for x, n in zip((r1, r2, r3), ("R1", "R2", "R3"))]
    if modo == "y_a_delta":
        rab, rbc, rca = electrica.estrella_a_delta(*valores)
        return _salida(
            [r"P = R_aR_b + R_bR_c + R_cR_a",
             r"R_{ab} = \frac{P}{R_c},\; R_{bc} = \frac{P}{R_a},\; R_{ca} = \frac{P}{R_b}"],
            [_r("Rab", rab, "Ω"), _r("Rbc", rbc, "Ω"), _r("Rca", rca, "Ω")],
            ["Entradas: R1 = Ra, R2 = Rb, R3 = Rc (del centro a los nodos a, b, c)."])
    ra, rb, rc = electrica.delta_a_estrella(*valores)
    return _salida(
        [r"S = R_{ab} + R_{bc} + R_{ca}",
         r"R_a = \frac{R_{ab}R_{ca}}{S},\; R_b = \frac{R_{ab}R_{bc}}{S},\; R_c = \frac{R_{bc}R_{ca}}{S}"],
        [_r("Ra", ra, "Ω"), _r("Rb", rb, "Ω"), _r("Rc", rc, "Ω")],
        ["Entradas: R1 = Rab, R2 = Rbc, R3 = Rca (entre pares de nodos)."])


def divisor_voltaje(vt, rx, otras):
    v = numero(vt, "voltaje total")
    r = numero(rx, "Rx", positivo=True)
    resto = lista_numeros(otras, "otras resistencias", positivos=True)
    total = r + sum(resto)
    return _salida(
        [r"V_x = V_t\,\frac{R_x}{R_x + \sum R_i}"],
        [_r("Voltaje en Rx", v * r / total, "V"), _r("Corriente del circuito", v / total, "A"),
         _r("Resistencia total", total, "Ω")])


def termomagnetico(calibre="", amperes="", temperatura="60"):
    t = int(numero(temperatura, "temperatura"))
    calibre = str(calibre).strip()
    if calibre:
        c = electrica.normalizar_calibre(calibre)
        resultados = [_r("Calibre", f"{c} AWG"), _r("Ampacidad (cobre)", electrica.ampacidad(c, t), "A"),
                      _r("Interruptor máximo", electrica.interruptor_maximo(c, t), "A")]
    elif str(amperes).strip():
        a = numero(amperes, "interruptor", positivo=True)
        c = electrica.calibre_minimo(a, t)
        resultados = [_r("Calibre mínimo de cobre", f"{c} AWG"),
                      _r("Ampacidad de ese calibre", electrica.ampacidad(c, t), "A")]
    else:
        raise ValueError("Escribe un calibre o la capacidad del interruptor.")
    return _salida(
        [rf"I_{{interruptor}} \le I_{{conductor}}\ ({t}\,^\circ\mathrm{{C}})"],
        resultados, [electrica.AVISO_NORMA.replace("\n", " ")])


# ---------------------------------------------------------------------------
# Mecánica
# ---------------------------------------------------------------------------

G = 9.80665  # m/s², gravedad estándar


def presion_hidrostatica(densidad, profundidad, presion_atm="101325"):
    rho = numero(densidad, "densidad", positivo=True)
    h = numero(profundidad, "profundidad", minimo=0)
    patm = numero(presion_atm, "presión atmosférica", minimo=0, opcional=True) or 0.0
    p = rho * G * h
    return _salida(
        [r"P_{man} = \rho\,g\,h", r"P_{abs} = P_{atm} + \rho\,g\,h"],
        [_r("Presión manométrica", p, "Pa"), _r("Presión absoluta", p + patm, "Pa"),
         _r("Presión manométrica", p / 1000, "kPa")],
        [f"g = {G} m/s² (gravedad estándar)."])


def trabajo_isobarico(presion, delta_v):
    p = numero(presion, "presión")
    dv = numero(delta_v, "cambio de volumen")
    return _salida([r"W = P\,\Delta V"], [_r("Trabajo realizado por el gas", p * dv, "J")],
                   ["Solo para procesos a presión constante. W > 0: el gas se expande."])


def fuerza_centripeta(masa, velocidad, radio):
    m = numero(masa, "masa", positivo=True)
    v = numero(velocidad, "velocidad")
    r = numero(radio, "radio", positivo=True)
    return _salida(
        [r"a_c = \frac{v^2}{r}", r"F_c = m\,\frac{v^2}{r}", r"\omega = \frac{v}{r}"],
        [_r("Aceleración centrípeta", v * v / r, "m/s²"), _r("Fuerza centrípeta", m * v * v / r, "N"),
         _r("Velocidad angular", v / r, "rad/s"), _r("Velocidad angular", v / r * 60 / (2 * math.pi), "rpm")])


def momento_fuerza(fuerza, distancia, angulo="90"):
    f = numero(fuerza, "fuerza")
    d = numero(distancia, "distancia")
    th = numero(angulo, "ángulo", opcional=True)
    th = 90.0 if th is None else th
    m = f * d * math.sin(math.radians(th))
    return _salida([r"M = F\,d\,\sin\theta"], [_r("Momento (par)", m, "N·m")],
                   ["θ es el ángulo entre la fuerza y el brazo de palanca."])


# ---------------------------------------------------------------------------
# Civil
# ---------------------------------------------------------------------------


def reacciones_viga(longitud, puntuales="", distribuidas=""):
    """Viga simplemente apoyada: apoyo A en x = 0 y apoyo B en x = L."""
    L = numero(longitud, "longitud", positivo=True)
    fuerzas = []  # (magnitud, posición, descripción)
    for parte in [p.strip() for p in str(puntuales).split(",") if p.strip()]:
        if "@" not in parte:
            raise ValueError(f"Carga puntual '{parte}': usa el formato valor@posición, p. ej. 100@2.")
        val, pos = parte.split("@", 1)
        P, x = numero(val, "carga puntual"), numero(pos, "posición")
        if not 0 <= x <= L:
            raise ValueError(f"La carga {parte} está fuera de la viga (0 a {formato(L)}).")
        fuerzas.append((P, x))
    for parte in [p.strip() for p in str(distribuidas).split(",") if p.strip()]:
        if "@" not in parte or ("-" not in parte.split("@", 1)[1] and ":" not in parte):
            raise ValueError(f"Carga distribuida '{parte}': usa valor@inicio-fin, p. ej. 200@3-7.")
        val, rango = parte.split("@", 1)
        sep = ":" if ":" in rango else "-"
        ini, fin = rango.split(sep, 1)
        q, x1, x2 = numero(val, "carga distribuida"), numero(ini, "inicio"), numero(fin, "fin")
        if not 0 <= x1 < x2 <= L:
            raise ValueError(f"El tramo de {parte} debe cumplir 0 ≤ inicio < fin ≤ {formato(L)}.")
        fuerzas.append((q * (x2 - x1), (x1 + x2) / 2))
    if not fuerzas:
        raise ValueError("Agrega al menos una carga.")
    total = sum(P for P, _ in fuerzas)
    momento_a = sum(P * x for P, x in fuerzas)
    rb = momento_a / L
    ra = total - rb
    return _salida(
        [r"\sum M_A = 0 \;\Rightarrow\; R_B = \frac{\sum F_i\,x_i}{L}",
         r"\sum F_y = 0 \;\Rightarrow\; R_A = \sum F_i - R_B"],
        [_r("Reacción en A (x = 0)", ra), _r("Reacción en B (x = L)", rb),
         _r("Carga total", total)],
        ["Viga simplemente apoyada, cargas hacia abajo positivas. Las cargas distribuidas son "
         "uniformes y se sustituyen por su resultante en el centro del tramo. Las reacciones "
         "quedan en las mismas unidades de fuerza que las cargas."])


def inercia_rectangular(base, altura):
    b = numero(base, "base", positivo=True)
    h = numero(altura, "altura", positivo=True)
    A = b * h
    ix, iy = b * h ** 3 / 12, h * b ** 3 / 12
    return _salida(
        [r"I_x = \frac{b\,h^3}{12}", r"I_y = \frac{h\,b^3}{12}", r"S = \frac{I}{c}", r"r = \sqrt{I/A}"],
        [_r("Área", A, "u²"), _r("Ix (eje centroidal horizontal)", ix, "u⁴"),
         _r("Iy (eje centroidal vertical)", iy, "u⁴"), _r("Módulo de sección Sx", ix / (h / 2), "u³"),
         _r("Radio de giro rx", math.sqrt(ix / A), "u")],
        ["u = unidad de longitud que usaste (cm, m, in...)."])


def carga_equivalente(intensidad, longitud):
    q = numero(intensidad, "intensidad")
    L = numero(longitud, "longitud", positivo=True)
    return _salida([r"F_{eq} = q\,L", r"\bar{x} = \frac{L}{2}"],
                   [_r("Fuerza resultante", q * L), _r("Ubicación desde el inicio", L / 2)],
                   ["Carga uniformemente distribuida."])


FACTORES_FUERZA = {  # a newtons
    "N": 1.0, "kN": 1000.0, "kgf": G, "tf": 1000 * G,
    "lbf": 4.4482216152605, "kip": 4448.2216152605,
}


def conversion_fuerza(valor, unidad="kN"):
    v = numero(valor, "valor")
    if unidad not in FACTORES_FUERZA:
        raise ValueError("Unidad no reconocida.")
    n = v * FACTORES_FUERZA[unidad]
    return _salida(
        [r"1\,\mathrm{kgf} = 9.80665\,\mathrm{N}", r"1\,\mathrm{lbf} = 4.44822\,\mathrm{N}"],
        [_r(u, n / f, u) for u, f in FACTORES_FUERZA.items()])


# ---------------------------------------------------------------------------
# Administración, economía y finanzas
# ---------------------------------------------------------------------------


def pronostico_demanda(datos, periodos="1"):
    ys = lista_numeros(datos, "datos")
    if len(ys) < 2:
        raise ValueError("Se necesitan al menos 2 datos.")
    k = int(numero(periodos, "periodos a pronosticar", minimo=1))
    n = len(ys)
    xs = list(range(1, n + 1))
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    m = sxy / sxx
    b = my - m * mx
    sst = sum((y - my) ** 2 for y in ys)
    sse = sum((y - (m * x + b)) ** 2 for x, y in zip(xs, ys))
    r2 = 1 - sse / sst if sst else 1.0
    resultados = [_r("Pendiente m", m), _r("Ordenada b", b), _r("R²", r2)]
    resultados += [_r(f"Pronóstico periodo {n + i}", m * (n + i) + b) for i in range(1, k + 1)]
    avisos = ["Regresión lineal por mínimos cuadrados (t = 1, 2, ..., n)."]
    if n < 4:
        avisos.append("Con tan pocos datos el pronóstico es poco confiable.")
    return _salida([r"y = m\,t + b", r"m = \frac{\sum (t-\bar t)(y-\bar y)}{\sum (t-\bar t)^2}"],
                   resultados, avisos)


def interes_compuesto(capital, tasa, anios, capitalizaciones="1"):
    C = numero(capital, "capital", minimo=0)
    r = numero(tasa, "tasa anual") / 100
    t = numero(anios, "años", minimo=0)
    m = int(numero(capitalizaciones, "capitalizaciones"))
    if m == 0:
        M = C * math.exp(r * t)
        efectiva = math.exp(r) - 1
        formula = r"M = C\,e^{r t}"
    else:
        M = C * (1 + r / m) ** (m * t)
        efectiva = (1 + r / m) ** m - 1
        formula = r"M = C\left(1 + \frac{r}{m}\right)^{m t}"
    return _salida([formula], [_r("Monto final", M, "$"), _r("Interés ganado", M - C, "$"),
                               _r("Tasa efectiva anual", efectiva * 100, "%")])


def punto_equilibrio(costos_fijos, precio, costo_variable):
    CF = numero(costos_fijos, "costos fijos", minimo=0)
    p = numero(precio, "precio de venta unitario")
    cv = numero(costo_variable, "costo variable unitario")
    if p <= cv:
        raise ValueError("El precio debe ser mayor que el costo variable: si no, nunca hay utilidad.")
    q = CF / (p - cv)
    return _salida(
        [r"Q_{eq} = \frac{CF}{P - CV}"],
        [_r("Punto de equilibrio", q, "unidades"), _r("Ingresos en el equilibrio", q * p, "$"),
         _r("Margen de contribución unitario", p - cv, "$"),
         _r("Razón de margen de contribución", (p - cv) / p * 100, "%")])


def costo_marginal(funcion, cantidad=""):
    x = sp.Symbol("x")
    C = parsear(funcion, variables=("x",))
    Cm = sp.diff(C, x)
    formulas = [rf"C(x) = {sp.latex(C)}", rf"C'(x) = {sp.latex(sp.simplify(Cm))}",
                rf"\bar{{C}}(x) = \frac{{C(x)}}{{x}} = {sp.latex(sp.simplify(C / x))}"]
    resultados = []
    if str(cantidad).strip():
        q = numero(cantidad, "cantidad", positivo=True)
        resultados = [_r("Costo total C(q)", float(C.subs(x, q))),
                      _r("Costo marginal C'(q)", float(Cm.subs(x, q))),
                      _r("Costo promedio C(q)/q", float(C.subs(x, q)) / q),
                      _r("Costo real de la unidad q+1", float(C.subs(x, q + 1) - C.subs(x, q)))]
    return _salida(formulas, resultados, ["El costo marginal aproxima el costo de producir una unidad más."])


def vpn_tir(tasa, flujos):
    r = numero(tasa, "tasa de descuento") / 100
    fs = lista_numeros(flujos, "flujos")
    if len(fs) < 2:
        raise ValueError("Escribe la inversión inicial (negativa) y al menos un flujo.")

    def vpn(i):
        return sum(f / (1 + i) ** t for t, f in enumerate(fs))

    resultados = [_r("VPN", vpn(r), "$")]
    tir = _tir(vpn, fs)
    resultados.append(_r("TIR", tir * 100 if tir is not None else "no existe / no es única", "%" if tir is not None else ""))
    acumulado, recuperacion = 0.0, None
    for t, f in enumerate(fs):
        anterior = acumulado
        acumulado += f
        if t > 0 and anterior < 0 <= acumulado and f != 0:
            recuperacion = t - 1 + (-anterior) / f
            break
    resultados.append(_r("Periodo de recuperación", recuperacion if recuperacion is not None else "no se recupera",
                         "periodos" if recuperacion is not None else ""))
    avisos = ["El primer flujo es el periodo 0 (normalmente la inversión, negativa)."]
    if tir is not None:
        avisos.append("VPN > 0 ⇔ el proyecto rinde más que la tasa de descuento." if vpn(r) > 0
                      else "VPN ≤ 0: el proyecto no supera la tasa de descuento.")
    return _salida([r"VPN = \sum_{t=0}^{n} \frac{F_t}{(1+i)^t}", r"VPN(TIR) = 0"], resultados, avisos)


def _tir(vpn, fs):
    cambios = sum(1 for a, b in zip(fs, fs[1:]) if (a < 0) != (b < 0) and a != 0 and b != 0)
    if cambios != 1:
        return None
    a, b = -0.9999, 10.0
    fa, fb = vpn(a), vpn(b)
    if fa * fb > 0:
        return None
    for _ in range(200):
        c = (a + b) / 2
        fc = vpn(c)
        if abs(fc) < 1e-10 or (b - a) < 1e-12:
            return c
        if fa * fc < 0:
            b, fb = c, fc
        else:
            a, fa = c, fc
    return (a + b) / 2


def amortizacion(monto, tasa, meses):
    P = numero(monto, "monto del préstamo", positivo=True)
    i = numero(tasa, "tasa anual", minimo=0) / 100 / 12
    n = int(numero(meses, "número de pagos", minimo=1))
    pago = P / n if i == 0 else P * i / (1 - (1 + i) ** -n)
    return _salida(
        [r"A = P\,\frac{i}{1 - (1+i)^{-n}},\quad i = \frac{\text{tasa anual}}{12}"],
        [_r("Pago mensual", pago, "$"), _r("Total pagado", pago * n, "$"),
         _r("Intereses totales", pago * n - P, "$")])


# ---------------------------------------------------------------------------
# Registro de módulos para la interfaz
# ---------------------------------------------------------------------------


def _c(id_, etiqueta, unidad="", ejemplo="", tipo="texto", opciones=None, valor=""):
    campo = {"id": id_, "etiqueta": etiqueta, "unidad": unidad, "ejemplo": ejemplo, "tipo": tipo, "valor": valor}
    if opciones:
        campo["opciones"] = opciones
    return campo


MODULOS = {
    "resistencias": ("Eléctrica", "Resistencias en serie y paralelo", resistencias, [
        _c("valores", "Resistencias", "Ω", "100, 220, 330"),
        _c("modo", "Conexión", tipo="opciones", valor="serie",
           opciones=[["serie", "Serie"], ["paralelo", "Paralelo"]])]),
    "ley_ohm": ("Eléctrica", "Ley de Ohm y potencia", ley_ohm, [
        _c("voltaje", "Voltaje", "V", "12"), _c("corriente", "Corriente", "A", ""),
        _c("resistencia", "Resistencia", "Ω", "220")]),
    "y_delta": ("Eléctrica", "Conversión estrella ↔ delta", conversion_y_delta, [
        _c("modo", "Dirección", tipo="opciones", valor="y_a_delta",
           opciones=[["y_a_delta", "Estrella (Y) → Delta (Δ)"], ["delta_a_y", "Delta (Δ) → Estrella (Y)"]]),
        _c("r1", "R1 (Ra o Rab)", "Ω", "10"), _c("r2", "R2 (Rb o Rbc)", "Ω", "20"),
        _c("r3", "R3 (Rc o Rca)", "Ω", "30")]),
    "divisor": ("Eléctrica", "Divisor de voltaje", divisor_voltaje, [
        _c("vt", "Voltaje total", "V", "12"), _c("rx", "Resistencia Rx", "Ω", "1000"),
        _c("otras", "Otras resistencias en serie", "Ω", "2000")]),
    "termomagnetico": ("Eléctrica", "Conductor y protección termomagnética", termomagnetico, [
        _c("calibre", "Calibre AWG (o deja vacío)", "", "12"),
        _c("amperes", "o capacidad del interruptor", "A", ""),
        _c("temperatura", "Temperatura de terminales", tipo="opciones", valor="60",
           opciones=[["60", "60 °C"], ["75", "75 °C"], ["90", "90 °C"]])]),
    "presion": ("Mecánica", "Presión hidrostática", presion_hidrostatica, [
        _c("densidad", "Densidad del fluido", "kg/m³", "1000"), _c("profundidad", "Profundidad", "m", "10"),
        _c("presion_atm", "Presión atmosférica", "Pa", "", valor="101325")]),
    "trabajo": ("Mecánica", "Trabajo a presión constante", trabajo_isobarico, [
        _c("presion", "Presión", "Pa", "200000"), _c("delta_v", "Cambio de volumen ΔV", "m³", "0.05")]),
    "centripeta": ("Mecánica", "Movimiento circular: fuerza centrípeta", fuerza_centripeta, [
        _c("masa", "Masa", "kg", "2"), _c("velocidad", "Velocidad tangencial", "m/s", "5"),
        _c("radio", "Radio", "m", "1.5")]),
    "momento": ("Mecánica", "Momento de una fuerza (par)", momento_fuerza, [
        _c("fuerza", "Fuerza", "N", "50"), _c("distancia", "Brazo de palanca", "m", "0.3"),
        _c("angulo", "Ángulo entre fuerza y brazo", "°", "", valor="90")]),
    "viga": ("Civil", "Reacciones en viga simplemente apoyada", reacciones_viga, [
        _c("longitud", "Longitud L", "m", "10"),
        _c("puntuales", "Cargas puntuales (valor@posición)", "", "100@2, 50@4.5"),
        _c("distribuidas", "Cargas distribuidas (valor@inicio-fin)", "", "20@3-7")]),
    "inercia": ("Civil", "Sección rectangular: inercia y módulo de sección", inercia_rectangular, [
        _c("base", "Base b", "", "20"), _c("altura", "Altura h", "", "40")]),
    "carga_eq": ("Civil", "Carga distribuida equivalente", carga_equivalente, [
        _c("intensidad", "Intensidad q (fuerza/longitud)", "", "15"), _c("longitud", "Longitud L", "", "6")]),
    "fuerza": ("Civil", "Conversión de unidades de fuerza", conversion_fuerza, [
        _c("valor", "Valor", "", "10"),
        _c("unidad", "Unidad", tipo="opciones", valor="kN",
           opciones=[[u, u] for u in FACTORES_FUERZA])]),
    "pronostico": ("Economía y finanzas", "Pronóstico de demanda (regresión lineal)", pronostico_demanda, [
        _c("datos", "Datos históricos, en orden", "", "120, 135, 150, 160, 178"),
        _c("periodos", "Periodos a pronosticar", "", "", valor="2")]),
    "interes": ("Economía y finanzas", "Interés compuesto", interes_compuesto, [
        _c("capital", "Capital inicial", "$", "10000"), _c("tasa", "Tasa nominal anual", "%", "10"),
        _c("anios", "Plazo", "años", "5"),
        _c("capitalizaciones", "Capitalización", tipo="opciones", valor="12",
           opciones=[["1", "Anual"], ["2", "Semestral"], ["4", "Trimestral"], ["12", "Mensual"],
                     ["365", "Diaria"], ["0", "Continua"]])]),
    "vpn": ("Economía y finanzas", "VPN, TIR y periodo de recuperación", vpn_tir, [
        _c("tasa", "Tasa de descuento (TREMA)", "%", "12"),
        _c("flujos", "Flujos (periodo 0, 1, 2...)", "$", "-10000, 3000, 4000, 4500, 5000")]),
    "amortizacion": ("Economía y finanzas", "Préstamo con pagos fijos", amortizacion, [
        _c("monto", "Monto", "$", "100000"), _c("tasa", "Tasa anual", "%", "18"),
        _c("meses", "Número de pagos mensuales", "", "24")]),
    "equilibrio": ("Economía y finanzas", "Punto de equilibrio", punto_equilibrio, [
        _c("costos_fijos", "Costos fijos", "$", "50000"), _c("precio", "Precio de venta unitario", "$", "120"),
        _c("costo_variable", "Costo variable unitario", "$", "70")]),
    "costo_marginal": ("Economía y finanzas", "Costo total, marginal y promedio", costo_marginal, [
        _c("funcion", "Costo total C(x)", "", "0.01x^3 - 2x^2 + 150x + 5000"),
        _c("cantidad", "Cantidad q (opcional)", "", "50")]),
}


def lista_modulos():
    return [{"id": k, "categoria": c, "titulo": t, "campos": campos}
            for k, (c, t, _, campos) in MODULOS.items()]


def ejecutar_modulo(id_, valores):
    if id_ not in MODULOS:
        raise ValueError("Módulo desconocido.")
    _, titulo, fn, campos = MODULOS[id_]
    argumentos = {c["id"]: valores.get(c["id"], c.get("valor", "")) for c in campos}
    salida = fn(**argumentos)
    salida["titulo"] = titulo
    return salida
