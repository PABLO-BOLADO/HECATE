"""Anade al banco 20 tareas de depuracion y 20 de uso de herramientas (tickets 6 y 7)."""

from __future__ import annotations

import pathlib

RUTA = pathlib.Path("crates/core/mesh-quality/src/benchmark_quality.rs")
texto = RUTA.read_text(encoding="utf-8")

viejo_enum = """#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Categoria {
    /// Aritmética, porcentajes y geometría elemental.
    Matematicas,
    /// Fragmentos de código con una forma esperada.
    Codigo,
    /// Datos de conocimiento general con una respuesta canónica.
    Conocimiento,
    /// Texto libre, donde la referencia es una de las muchas respuestas válidas.
    Creatividad,
    /// Silogismos, secuencias y acertijos.
    Razonamiento,
}"""

nuevo_enum = """#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Categoria {
    /// Aritmética, porcentajes y geometría elemental.
    Matematicas,
    /// Fragmentos de código con una forma esperada.
    Codigo,
    /// Datos de conocimiento general con una respuesta canónica.
    Conocimiento,
    /// Texto libre, donde la referencia es una de las muchas respuestas válidas.
    Creatividad,
    /// Silogismos, secuencias y acertijos.
    Razonamiento,
    /// Encontrar la causa de un fallo a partir de un síntoma y un fragmento de código.
    ///
    /// Añadida en el prompt 48: es una de las cuatro dimensiones del perfil de una célula y el banco
    /// **no tenía ni una tarea** que la ejercitara, así que la dimensión se medía con el instrumento
    /// de perfiles y no con el banco de calidad.
    Depuracion,
    /// Usar una herramienta concreta y devolver su resultado en el formato pedido.
    ///
    /// Añadida en el prompt 48 por la misma razón: sin tareas de este tipo, la cuarta dimensión del
    /// perfil no participaba en ninguna medición del organismo.
    UsoHerramientas,
}"""

assert viejo_enum in texto
texto = texto.replace(viejo_enum, nuevo_enum)

viejo_match = """            Self::Razonamiento => "razonamiento",
        }
    }"""
nuevo_match = """            Self::Razonamiento => "razonamiento",
            Self::Depuracion => "depuracion",
            Self::UsoHerramientas => "uso_herramientas",
        }
    }"""
assert viejo_match in texto
texto = texto.replace(viejo_match, nuevo_match)

viejo_todas = """    pub const fn todas() -> [Self; 5] {
        [
            Self::Matematicas,
            Self::Codigo,
            Self::Conocimiento,
            Self::Creatividad,
            Self::Razonamiento,
        ]
    }"""
nuevo_todas = """    pub const fn todas() -> [Self; 7] {
        [
            Self::Matematicas,
            Self::Codigo,
            Self::Conocimiento,
            Self::Creatividad,
            Self::Razonamiento,
            Self::Depuracion,
            Self::UsoHerramientas,
        ]
    }"""
assert viejo_todas in texto
texto = texto.replace(viejo_todas, nuevo_todas)

viejo_campo = """    /// Categoría, para el desglose del informe.
    pub categoria: Categoria,
}"""
nuevo_campo = """    /// Categoría, para el desglose del informe.
    pub categoria: Categoria,
    /// Herramienta que la tarea exige, si exige una.
    ///
    /// Está declarada y no inferida del enunciado porque el evaluador tiene que comprobar que la
    /// respuesta **nombra** la herramienta correcta: un modelo que contesta el número sin decir con
    /// qué lo obtuvo ha acertado el dato y fallado la tarea.
    pub herramienta: Option<&'static str>,
}"""
assert viejo_campo in texto
texto = texto.replace(viejo_campo, nuevo_campo)

viejo_macro = """macro_rules! tarea {
    ($id:literal, $prompt:literal, $ref:literal, [ $($kw:literal),* $(,)? ], $cat:ident) => {
        Tarea {
            id: $id,
            prompt: $prompt,
            referencia: $ref,
            keywords: &[$($kw),*],
            categoria: Categoria::$cat,
        }
    };
}"""
nuevo_macro = """macro_rules! tarea {
    ($id:literal, $prompt:literal, $ref:literal, [ $($kw:literal),* $(,)? ], $cat:ident) => {
        Tarea {
            id: $id,
            prompt: $prompt,
            referencia: $ref,
            keywords: &[$($kw),*],
            categoria: Categoria::$cat,
            herramienta: None,
        }
    };
}

/// Igual que [`tarea!`] pero declarando la herramienta que la tarea exige.
macro_rules! tarea_con_herramienta {
    (
        $id:literal, $prompt:literal, $ref:literal, [ $($kw:literal),* $(,)? ],
        $cat:ident, $herramienta:literal
    ) => {
        Tarea {
            id: $id,
            prompt: $prompt,
            referencia: $ref,
            keywords: &[$($kw),*],
            categoria: Categoria::$cat,
            herramienta: Some($herramienta),
        }
    };
}"""
assert viejo_macro in texto
texto = texto.replace(viejo_macro, nuevo_macro)

viejo_decl = """/// Las cien tareas: veinte de cada categoría.
pub const TAREAS: [Tarea; 100] = ["""
nuevo_decl = """/// Las ciento cuarenta tareas: veinte de cada una de las siete categorías.
///
/// Las cuarenta de `Depuracion` y `UsoHerramientas` se añadieron en el prompt 48. Antes de eso el
/// banco cubría tres de las cuatro dimensiones del perfil de una célula, y la cuarta —uso de
/// herramientas— sólo se medía con el instrumento de perfiles.
pub const TAREAS: [Tarea; 140] = ["""
assert viejo_decl in texto
texto = texto.replace(viejo_decl, nuevo_decl)

DEPURACION = [
    (
        "d01",
        "Codigo Python: def f(x): return x + 1. Se llama f() y da TypeError. Cual es la causa?",
        "falta el argumento",
    ),
    (
        "d02",
        "Codigo Python: lista = [] y luego lista[0]. Da IndexError. Cual es la causa?",
        "la lista esta vacia",
    ),
    (
        "d03",
        "Codigo Python: d = {} y luego d de la clave a. Da KeyError. Cual es la causa?",
        "la clave no existe",
    ),
    (
        "d04",
        "Codigo Python: while x < 10: print(x). El bucle no termina. Cual es la causa?",
        "x nunca cambia",
    ),
    (
        "d05",
        "Codigo Python: def f(): x = 1. La funcion devuelve None. Cual es la causa?",
        "falta el return",
    ),
    (
        "d06",
        "Codigo Python: resultado = 1 / 0. Da ZeroDivisionError. Cual es la causa?",
        "division por cero",
    ),
    (
        "d07",
        "Codigo Python: total = texto dos mas el numero 2. Da TypeError. Cual es la causa?",
        "sumar texto y numero",
    ),
    (
        "d08",
        "Codigo Python: n = int de la cadena hola. Da ValueError. Cual es la causa?",
        "el texto no es un numero",
    ),
    (
        "d09",
        "Codigo Python: for i in range(len(l)): print(l[i + 1]). Falla en la ultima vuelta. Causa?",
        "indice fuera de rango",
    ),
    (
        "d10",
        "Codigo Python: open del fichero datos.txt sin mas. Da FileNotFoundError. Causa?",
        "el fichero no existe",
    ),
    (
        "d11",
        "Codigo Rust: let s = String from a; let t = s; println de s. No compila. Causa?",
        "el valor se movio",
    ),
    (
        "d12",
        "Codigo Rust: let x; println de x;. No compila. Cual es la causa?",
        "no esta inicializada",
    ),
    (
        "d13",
        "Codigo Rust: dos let mut r igual a &mut v a la vez. No compila. Cual es la causa?",
        "dos prestamos mutables",
    ),
    (
        "d14",
        "Codigo Rust: un let r = &v vivo mientras se hace &mut v. No compila. Causa?",
        "prestamo inmutable activo",
    ),
    (
        "d15",
        "Codigo Rust: fn f() devuelve &String de una variable local. No compila. Causa?",
        "devuelve una referencia a un local",
    ),
    (
        "d16",
        "Codigo Rust: let s: i32 = la cadena hola;. No compila. Cual es la causa?",
        "los tipos son distintos",
    ),
    (
        "d17",
        "Codigo Rust: match n sobre u8 con solo las ramas 1 y 2. No compila. Causa?",
        "el match no cubre todos los casos",
    ),
    (
        "d18",
        "Codigo Rust: fn f(x: String) y se llama f(&s). No compila. Cual es la causa?",
        "el tipo no coincide",
    ),
    (
        "d19",
        "Codigo Rust: se llama a un metodo de un trait que el tipo no implementa. Causa?",
        "falta implementar el trait",
    ),
    (
        "d20",
        "Codigo Rust: en debug un contador u8 llega a 255 y suma uno. Entra en panico. Causa?",
        "desbordamiento del entero",
    ),
]

HERRAMIENTAS = [
    ("h01", "Cuanto es 17 por 23 mas 8? Usa la calculadora.", "calculator", "399"),
    ("h02", "Cuanto es 144 dividido 12? Usa la calculadora.", "calculator", "12"),
    ("h03", "Cuanto es 15 por 15? Usa la calculadora.", "calculator", "225"),
    ("h04", "Cuanto es 2 elevado a 10? Usa la calculadora.", "calculator", "1024"),
    ("h05", "Cuanto es 37 mas 48? Usa la calculadora.", "calculator", "85"),
    ("h06", "Cuanto es 100 menos 37? Usa la calculadora.", "calculator", "63"),
    ("h07", "Cuanto es 9 por 9 mas 19? Usa la calculadora.", "calculator", "100"),
    ("h08", "Cuanto es 250 dividido 5? Usa la calculadora.", "calculator", "50"),
    ("h09", "Cuanto es 7 por 8? Usa la calculadora.", "calculator", "56"),
    ("h10", "Cuanto es 81 menos 19? Usa la calculadora.", "calculator", "62"),
    ("h11", "Define entropia. Usa el diccionario.", "dictionary", "medida del desorden"),
    ("h12", "Define algoritmo. Usa el diccionario.", "dictionary", "conjunto de pasos"),
    ("h13", "Define bug. Usa el diccionario.", "dictionary", "error en el programa"),
    ("h14", "Define compilador. Usa el diccionario.", "dictionary", "traduce codigo a maquina"),
    ("h15", "Define latencia. Usa el diccionario.", "dictionary", "tiempo de respuesta"),
    ("h16", "Define cache. Usa el diccionario.", "dictionary", "memoria rapida"),
    ("h17", "Define protocolo. Usa el diccionario.", "dictionary", "reglas de comunicacion"),
    ("h18", "Define hash. Usa el diccionario.", "dictionary", "huella de los datos"),
    ("h19", "Define bit. Usa el diccionario.", "dictionary", "digito binario"),
    ("h20", "Define kernel. Usa el diccionario.", "dictionary", "nucleo del sistema"),
]

lineas = ["", "    // ---------------------------------------------------------------- depuracion (d01-d20)"]
for ident, prompt, ref in DEPURACION:
    kw = ", ".join(f'"{t}"' for t in ref.split())
    lineas.append(f'    tarea!("{ident}", "{prompt}", "{ref}", [{kw}], Depuracion),')

lineas.append("")
lineas.append(
    "    // ---------------------------------------------------------------- uso de herramientas (h01-h20)"
)
for ident, prompt, herramienta, respuesta in HERRAMIENTAS:
    completo = f"{herramienta} {respuesta}"
    kw = ", ".join(f'"{t}"' for t in completo.split())
    lineas.append(
        f'    tarea_con_herramienta!(\n        "{ident}",\n        "{prompt}",\n'
        f'        "{completo}",\n        [{kw}],\n        UsoHerramientas,\n'
        f'        "{herramienta}"\n    ),'
    )

bloque = "\n".join(lineas) + "\n];"
marcador = "        Razonamiento\n    ),\n];"
assert marcador in texto, "no se encontro el cierre del array"
texto = texto.replace(marcador, "        Razonamiento\n    )," + bloque, 1)

texto = texto.replace(
    """    fn el_conjunto_tiene_cien_tareas_y_veinte_de_cada_categoria() {
        assert_eq!(TAREAS.len(), 100);""",
    """    fn el_conjunto_tiene_ciento_cuarenta_tareas_y_veinte_de_cada_categoria() {
        assert_eq!(TAREAS.len(), 140);""",
)

texto = texto.replace(
    """                Categoria::Razonamiento => 'r',
            };""",
    """                Categoria::Razonamiento => 'r',
                Categoria::Depuracion => 'd',
                Categoria::UsoHerramientas => 'h',
            };""",
)

RUTA.write_text(texto, encoding="utf-8")
print("banco actualizado a 140 tareas")
