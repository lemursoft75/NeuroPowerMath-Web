"""Cálculos de ingeniería eléctrica."""

# ---------------------------------------------------------------------------
# Conversión estrella (Y) <-> delta (Δ)
#
# Convención: los nodos son a, b y c.
#   Estrella: Ra, Rb, Rc van del centro a los nodos a, b, c.
#   Delta:    Rab, Rbc, Rca van entre los pares de nodos.
# ---------------------------------------------------------------------------


def _validar_positivas(*valores):
    for v in valores:
        if v <= 0:
            raise ValueError("Las resistencias deben ser mayores que cero.")


def estrella_a_delta(ra, rb, rc):
    """Rab = P/Rc, Rbc = P/Ra, Rca = P/Rb con P = RaRb + RbRc + RcRa."""
    _validar_positivas(ra, rb, rc)
    p = ra * rb + rb * rc + rc * ra
    return p / rc, p / ra, p / rb


def delta_a_estrella(rab, rbc, rca):
    """Ra = RabRca/S, Rb = RabRbc/S, Rc = RbcRca/S con S = Rab + Rbc + Rca."""
    _validar_positivas(rab, rbc, rca)
    s = rab + rbc + rca
    return rab * rca / s, rab * rbc / s, rbc * rca / s


# ---------------------------------------------------------------------------
# Conductores de cobre y protección termomagnética
#
# Ampacidad: NOM-001-SEDE-2012 Tabla 310-15(b)(16) (equivalente a NEC Tabla
# 310.16): cobre, no más de 3 conductores portadores de corriente en
# canalización, cable o directamente enterrados, temperatura ambiente 30 °C.
# Protección máxima de conductores pequeños: NOM 240-4(d) / NEC 240.4(D):
# 14 AWG -> 15 A, 12 AWG -> 20 A, 10 AWG -> 30 A.
# ---------------------------------------------------------------------------

AMPACIDAD_COBRE = {
    # calibre: (60 °C, 75 °C, 90 °C)
    "14": (15, 20, 25),
    "12": (20, 25, 30),
    "10": (30, 35, 40),
    "8": (40, 50, 55),
    "6": (55, 65, 75),
    "4": (70, 85, 95),
    "3": (85, 100, 115),
    "2": (95, 115, 130),
    "1": (110, 130, 145),
    "1/0": (125, 150, 170),
    "2/0": (145, 175, 195),
    "3/0": (165, 200, 225),
    "4/0": (195, 230, 260),
}

PROTECCION_MAXIMA_CONDUCTOR_PEQUENO = {"14": 15, "12": 20, "10": 30}

# Capacidades nominales normalizadas de interruptores (NOM 240-6 / NEC 240.6(A)).
INTERRUPTORES_NORMALIZADOS = (
    15, 20, 25, 30, 35, 40, 45, 50, 60, 70, 80, 90, 100,
    110, 125, 150, 175, 200, 225, 250,
)

COLUMNAS_TEMPERATURA = {60: 0, 75: 1, 90: 2}

AVISO_NORMA = (
    "Uso educativo. Supone cobre, ≤3 conductores portadores en canalización y 30 °C.\n"
    "Aplica factores de corrección por temperatura y agrupamiento, caída de tensión\n"
    "y la temperatura nominal de las terminales. Valida con la NOM-001-SEDE vigente."
)


def _columna(temperatura):
    if temperatura not in COLUMNAS_TEMPERATURA:
        raise ValueError("La temperatura debe ser 60, 75 o 90 °C.")
    return COLUMNAS_TEMPERATURA[temperatura]


def normalizar_calibre(calibre):
    c = str(calibre).strip().upper().replace("AWG", "").strip()
    if c not in AMPACIDAD_COBRE:
        validos = ", ".join(AMPACIDAD_COBRE)
        raise ValueError(f"Calibre no registrado. Calibres válidos (AWG): {validos}.")
    return c


def ampacidad(calibre, temperatura=60):
    return AMPACIDAD_COBRE[normalizar_calibre(calibre)][_columna(temperatura)]


def interruptor_maximo(calibre, temperatura=60):
    """Mayor interruptor normalizado que protege al conductor (criterio conservador)."""
    c = normalizar_calibre(calibre)
    limite = ampacidad(c, temperatura)
    if c in PROTECCION_MAXIMA_CONDUCTOR_PEQUENO:
        limite = min(limite, PROTECCION_MAXIMA_CONDUCTOR_PEQUENO[c])
    candidatos = [i for i in INTERRUPTORES_NORMALIZADOS if i <= limite]
    return max(candidatos)


def calibre_minimo(amperes_interruptor, temperatura=60):
    """Calibre más delgado que queda protegido por un interruptor de esa capacidad."""
    if amperes_interruptor <= 0:
        raise ValueError("La capacidad del interruptor debe ser mayor que cero.")
    for calibre in AMPACIDAD_COBRE:  # ordenado de más delgado a más grueso
        if interruptor_maximo(calibre, temperatura) >= amperes_interruptor:
            return calibre
    raise ValueError("Fuera del rango de la tabla (máximo 4/0 AWG).")
