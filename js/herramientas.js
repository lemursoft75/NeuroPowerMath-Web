// Definición de las herramientas de cálculo. Los módulos de ingeniería se
// leen del registro en Python (py/nucleo/ingenieria.py) al iniciar.

const variable = {
  id: "variable", etiqueta: "Variable", tipo: "opciones", valor: "",
  opciones: [["", "Automática"], ["x", "x"], ["y", "y"], ["z", "z"], ["t", "t"]],
};

export const GRUPOS = [
  { id: "numerica", titulo: "Calculadora" },
  { id: "calculo", titulo: "Cálculo" },
  { id: "algebra", titulo: "Álgebra" },
  { id: "edo", titulo: "Ecuaciones diferenciales" },
  { id: "graficas", titulo: "Gráficas" },
];

export const HERRAMIENTAS = [
  {
    id: "calculadora", grupo: "numerica", titulo: "Calculadora numérica", op: "aritmetica", vista: "calculadora",
    descripcion: "Operaciones con números: suma, resta, multiplicación, división, potencias, raíces, porcentajes, "
      + "factorial y funciones. Resultado exacto (fracciones y radicales) y decimal.",
    campos: [{ id: "expr", etiqueta: "Operación", tipo: "expr", placeholder: "2 + 3 × 4" }],
    ejemplos: [
      { expr: "2 + 3 × 4" }, { expr: "(15 − 3) ÷ 4" }, { expr: "1/3 + 1/6" }, { expr: "√2 × √8" },
      { expr: "15% × 200" }, { expr: "2^10" }, { expr: "sen(30°)" }, { expr: "sec(60°) + cot(45°)" }, { expr: "5!" },
    ],
  },
  {
    id: "derivar", grupo: "calculo", titulo: "Derivadas", op: "derivar",
    descripcion: "Derivadas de cualquier orden y derivadas parciales, con las reglas aplicadas.",
    campos: [
      { id: "expr", etiqueta: "f(x)", tipo: "expr", placeholder: "x^2 sen(x)" },
      { id: "orden", etiqueta: "Orden", tipo: "numero", valor: "1", min: 1, max: 10 },
      variable,
    ],
    ejemplos: [
      { expr: "3x^3 + 5x^2 - 2x + 7" }, { expr: "e^x sen(x)" }, { expr: "(x^2 + 1)/(x + 3)" },
      { expr: "ln(cos(x))" }, { expr: "x^2 y + y^3", variable: "y" },
    ],
  },
  {
    id: "integrar", grupo: "calculo", titulo: "Integral indefinida", op: "integrar",
    descripcion: "Primitiva con la técnica usada (sustitución, partes, fracciones parciales…) y verificación derivando.",
    campos: [{ id: "expr", etiqueta: "f(x)", tipo: "expr", placeholder: "x e^x" }, variable],
    ejemplos: [
      { expr: "x e^(x^2)" }, { expr: "x cos(x)" }, { expr: "(2x + 5)/((x - 1)(x + 2))" },
      { expr: "4x^2/(1 - 8x^3)^4" }, { expr: "1/(x^2 + 4)" }, { expr: "x/√(x^2 + 4)" },
      { expr: "e^x sen(x)" }, { expr: "√(4 - x^2)" },
    ],
  },
  {
    id: "definida", grupo: "calculo", titulo: "Integral definida", op: "definida",
    descripcion: "Valor exacto, detección de integrales impropias y área sombreada.",
    campos: [
      { id: "expr", etiqueta: "f(x)", tipo: "expr", placeholder: "sen(x)" },
      { id: "a", etiqueta: "Desde a =", tipo: "texto", placeholder: "0", ancho: "corto" },
      { id: "b", etiqueta: "Hasta b =", tipo: "texto", placeholder: "pi", ancho: "corto" },
    ],
    ejemplos: [
      { expr: "sen(x)", a: "0", b: "pi" }, { expr: "x^2", a: "0", b: "3" },
      { expr: "1/√x", a: "0", b: "1" }, { expr: "e^(-x^2)", a: "-oo", b: "oo" },
      { expr: "1/x", a: "-1", b: "1" },
    ],
  },
  {
    id: "doble", grupo: "calculo", titulo: "Integral doble", op: "doble",
    descripcion: "Regiones rectangulares o generales: los límites interiores pueden depender de la otra variable.",
    campos: [
      { id: "expr", etiqueta: "f(x, y)", tipo: "expr", placeholder: "x y" },
      {
        id: "orden", etiqueta: "Orden de integración", tipo: "opciones", valor: "dydx",
        opciones: [["dydx", "dy dx (y interior: puede depender de x)"], ["dxdy", "dx dy (x interior: puede depender de y)"]],
      },
      { id: "x_a", etiqueta: "x desde", tipo: "texto", placeholder: "0", ancho: "corto" },
      { id: "x_b", etiqueta: "x hasta", tipo: "texto", placeholder: "1", ancho: "corto" },
      { id: "y_a", etiqueta: "y desde", tipo: "texto", placeholder: "0", ancho: "corto" },
      { id: "y_b", etiqueta: "y hasta", tipo: "texto", placeholder: "x", ancho: "corto" },
    ],
    ejemplos: [
      { expr: "x y", orden: "dydx", x_a: "0", x_b: "1", y_a: "0", y_b: "x" },
      { expr: "x^2 + y^2", orden: "dydx", x_a: "0", x_b: "1", y_a: "0", y_b: "1" },
      { expr: "e^(-x^2 - y^2)", orden: "dydx", x_a: "-2", x_b: "2", y_a: "-2", y_b: "2" },
      { expr: "x + y", orden: "dxdy", x_a: "0", x_b: "y", y_a: "0", y_b: "2" },
    ],
  },
  {
    id: "solido", grupo: "calculo", titulo: "Sólido de revolución", op: "solido",
    descripcion: "Volumen por discos o arandelas al girar alrededor del eje x, con modelo 3D.",
    campos: [
      { id: "expr", etiqueta: "Radio exterior f(x)", tipo: "expr", placeholder: "√x" },
      { id: "interior", etiqueta: "Radio interior g(x) (opcional)", tipo: "expr", placeholder: "" },
      { id: "a", etiqueta: "Desde a =", tipo: "texto", placeholder: "0", ancho: "corto" },
      { id: "b", etiqueta: "Hasta b =", tipo: "texto", placeholder: "4", ancho: "corto" },
    ],
    ejemplos: [
      { expr: "√x", interior: "", a: "0", b: "4" }, { expr: "sen(x)", interior: "", a: "0", b: "pi" },
      { expr: "x", interior: "x^2", a: "0", b: "1" }, { expr: "√(4 - x^2)", interior: "", a: "-2", b: "2" },
    ],
  },
  {
    id: "limite", grupo: "calculo", titulo: "Límites", op: "limite",
    descripcion: "Límites en un punto, laterales o al infinito.",
    campos: [
      { id: "expr", etiqueta: "f(x)", tipo: "expr", placeholder: "sen(x)/x" },
      { id: "punto", etiqueta: "x →", tipo: "texto", placeholder: "0", ancho: "corto" },
      {
        id: "lado", etiqueta: "Dirección", tipo: "opciones", valor: "ambos",
        opciones: [["ambos", "Ambos lados"], ["derecha", "Por la derecha (+)"], ["izquierda", "Por la izquierda (−)"]],
      },
    ],
    ejemplos: [
      { expr: "sen(x)/x", punto: "0" }, { expr: "(1 + 1/x)^x", punto: "oo" },
      { expr: "(x^2 - 4)/(x - 2)", punto: "2" }, { expr: "1/x", punto: "0", lado: "derecha" },
      { expr: "|x|/x", punto: "0" },
    ],
  },
  {
    id: "taylor", grupo: "calculo", titulo: "Series de Taylor", op: "taylor",
    descripcion: "Polinomio de Taylor o Maclaurin y comparación gráfica con la función.",
    campos: [
      { id: "expr", etiqueta: "f(x)", tipo: "expr", placeholder: "e^x" },
      { id: "punto", etiqueta: "Alrededor de x =", tipo: "texto", valor: "0", ancho: "corto" },
      { id: "orden", etiqueta: "Orden", tipo: "numero", valor: "5", min: 1, max: 15 },
    ],
    ejemplos: [{ expr: "e^x" }, { expr: "sen(x)", orden: "7" }, { expr: "ln(x)", punto: "1", orden: "4" }, { expr: "1/(1 - x)" }],
  },
  {
    id: "comparar", grupo: "calculo", titulo: "Revisar mi integral", op: "comparar",
    descripcion: "¿Tu resultado y el del libro son equivalentes? Dos primitivas son correctas si difieren en una constante.",
    campos: [
      { id: "f1", etiqueta: "Primitiva 1", tipo: "expr", placeholder: "sen(x)^2" },
      { id: "f2", etiqueta: "Primitiva 2", tipo: "expr", placeholder: "-cos(x)^2" },
      variable,
    ],
    ejemplos: [
      { f1: "sen(x)^2", f2: "-cos(x)^2" }, { f1: "ln|x|", f2: "ln(x)" },
      { f1: "-1/(9216x^9 - 3456x^6 + 432x^3 - 18)", f2: "1/(18(1 - 8x^3)^3)" },
    ],
  },
  {
    id: "ecuacion", grupo: "algebra", titulo: "Ecuaciones", op: "ecuacion",
    descripcion: "Soluciones exactas reales y complejas; si no hay forma cerrada, soluciones numéricas.",
    campos: [{ id: "expr", etiqueta: "Ecuación", tipo: "expr", placeholder: "x^2 - 5x + 6 = 0" }, variable],
    ejemplos: [
      { expr: "x^2 - 5x + 6 = 0" }, { expr: "x^3 - 6x^2 + 11x - 6 = 0" }, { expr: "x^2 + 2x + 5 = 0" },
      { expr: "2^x = 10" }, { expr: "cos(x) = x" },
    ],
  },
  {
    id: "sistema", grupo: "algebra", titulo: "Sistemas de ecuaciones", op: "sistema", vista: "sistema",
    descripcion: "Cualquier número de ecuaciones e incógnitas; lineales con forma matricial y regla de Cramer.",
    campos: [{ id: "expr", etiqueta: "Ecuaciones separadas por ;", tipo: "expr", placeholder: "2x + 3y = 12; x - y = 2" }],
    ejemplos: [
      { expr: "2x + 3y = 12; x - y = 2" }, { expr: "x + y + z = 6; x - y = 0; 2z = 4" },
      { expr: "x + y = 1; 2x + 2y = 2" }, { expr: "x^2 + y^2 = 25; x - y = 1" },
    ],
  },
  {
    id: "evaluar", grupo: "algebra", titulo: "Evaluar expresión", op: "evaluar",
    descripcion: "Valor exacto y aproximación con la precisión que elijas.",
    campos: [
      { id: "expr", etiqueta: "Expresión", tipo: "expr", placeholder: "√2·√8 + π" },
      { id: "digitos", etiqueta: "Dígitos", tipo: "numero", valor: "15", min: 1, max: 100 },
    ],
    ejemplos: [{ expr: "√2·√8 + π" }, { expr: "e^(i π)" }, { expr: "log10(1000) + ln(e^3)" }, { expr: "sen(π/6)^2", digitos: "30" }],
  },
  {
    id: "edo", grupo: "edo", titulo: "Ecuaciones diferenciales", op: "edo", vista: "edo",
    descripcion: "Solución general o particular (con condiciones iniciales), clasificación y verificación.",
    campos: [
      { id: "expr", etiqueta: "Ecuación", tipo: "expr", placeholder: "y'' + 4y = 0" },
      { id: "condiciones", etiqueta: "Condiciones iniciales (opcional)", tipo: "texto", placeholder: "y(0)=1, y'(0)=0" },
    ],
    ejemplos: [
      { expr: "y'' + 4y = 0", condiciones: "y(0)=1, y'(0)=0" }, { expr: "y' = x y" },
      { expr: "y' + 2y = e^(-x)" }, { expr: "y'' - 5y' + 6y = e^x" },
      { expr: "y'' + 2y' - 8y = sen(x)" }, { expr: "y'' + y = 0", condiciones: "y(0)=0, y'(0)=1" },
    ],
  },
  {
    id: "graficar", grupo: "graficas", titulo: "Graficar funciones", op: "graficar", vista: "lista",
    descripcion: "Hasta 6 funciones a la vez (separadas por ;) con zoom interactivo.",
    campos: [
      { id: "expr", etiqueta: "Funciones (separadas por ;)", tipo: "expr", placeholder: "sen(x); x^2/10" },
      { id: "xmin", etiqueta: "x mínimo", tipo: "texto", valor: "-10", ancho: "corto" },
      { id: "xmax", etiqueta: "x máximo", tipo: "texto", valor: "10", ancho: "corto" },
    ],
    ejemplos: [
      { expr: "sen(x); cos(x)", xmin: "-2pi", xmax: "2pi" }, { expr: "tan(x)" },
      { expr: "x^3 - 3x; 3x^2 - 3", xmin: "-3", xmax: "3" }, { expr: "e^x; ln(x)", xmin: "-3", xmax: "5" },
    ],
  },
];

// Botones del teclado matemático: [texto mostrado, texto insertado, desplazamiento del cursor]
export const TECLADO = [
  ["+", " + "], ["−", " − "], ["×", " × "], ["÷", " ÷ "], ["(", "("], [")", ")"],
  ["x²", "^2"], ["xⁿ", "^()", -1], ["√", "√()", -1], ["π", "π"], ["e", "e"],
  ["sen", "sen()", -1], ["cos", "cos()", -1], ["tan", "tan()", -1],
  ["sec", "sec()", -1], ["csc", "csc()", -1], ["cot", "cot()", -1],
  ["sen⁻¹", "arcsen()", -1], ["cos⁻¹", "arccos()", -1], ["tan⁻¹", "arctan()", -1], ["ln", "ln()", -1],
  ["|x|", "||", -1], ["=", " = "], ["∞", "oo"], ["y′", "y'"],
];

// Teclado de la calculadora numérica (5 columnas). Acción especial: "borrar", "retroceso" o "calcular".
export const TECLADO_CALCULADORA = [
  ["C", { accion: "borrar" }, 0, "funcion"], ["⌫", { accion: "retroceso" }, 0, "funcion"],
  ["(", "("], [")", ")"], ["÷", " ÷ ", 0, "operador"],
  ["7", "7", 0, "digito"], ["8", "8", 0, "digito"], ["9", "9", 0, "digito"], ["√", "√()", -1], ["×", " × ", 0, "operador"],
  ["4", "4", 0, "digito"], ["5", "5", 0, "digito"], ["6", "6", 0, "digito"], ["x²", "^2"], ["−", " − ", 0, "operador"],
  ["1", "1", 0, "digito"], ["2", "2", 0, "digito"], ["3", "3", 0, "digito"], ["xʸ", "^()", -1], ["+", " + ", 0, "operador"],
  ["0", "0", 0, "digito"], [".", ".", 0, "digito"], ["%", "%"], ["π", "π"], ["=", { accion: "calcular" }, 0, "igual"],
  ["sen", "sen()", -1], ["cos", "cos()", -1], ["tan", "tan()", -1], ["°", "°"], ["∛", "∛()", -1],
  ["sec", "sec()", -1], ["csc", "csc()", -1], ["cot", "cot()", -1], ["ⁿ√", "root(, )", -3], ["|x|", "||", -1],
  ["sen⁻¹", "arcsen()", -1], ["cos⁻¹", "arccos()", -1], ["tan⁻¹", "arctan()", -1], ["e", "e"], ["x³", "^3"],
  ["ln", "ln()", -1], ["log", "log10()", -1], ["eˣ", "e^()", -1], ["n!", "!"], ["1/x", "1/()", -1],
];
