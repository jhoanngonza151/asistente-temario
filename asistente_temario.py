"""
asistente_temario.py
--------------------
Lee el PDF de un reglamento o temario de admisión y hace dos cosas:

  1. CONSULTA: responde una pregunta usando SOLO el PDF, con número de
     página y la cita textual. Si la respuesta no está, lo dice.

       python asistente_temario.py consulta temario.pdf "¿cuál es la estatura mínima?"

  2. SIMULACRO: genera un examen de práctica de opción múltiple. Cada
     pregunta trae su página y la cita textual que justifica la respuesta.
     Guarda un .json (estructura completa) y un .md (para imprimir).

       python asistente_temario.py simulacro temario.pdf --preguntas 20

Nada de lo que devuelve el modelo se muestra ni se guarda sin verificarlo
antes: se valida contra un esquema JSON, se comprueba que la página citada
exista y que la cita aparezca de verdad, palabra por palabra, en esa página.
"""

import argparse
import json
import os
import re
import sys
from datetime import datetime

import anthropic
import jsonschema
from pypdf import PdfReader

import costos

# ---------------------------------------------------------------------------
# Configuración
# ---------------------------------------------------------------------------

MODELO = "claude-haiku-5-5"

# Límite de tokens que el modelo puede generar en una respuesta. Un simulacro
# de 20 preguntas con sus citas ocupa unos pocos miles de tokens; 16.000 deja
# margen sin acercarse al tiempo máximo de espera de una llamada sin streaming.
MAX_TOKENS = 16_000

# Por qué partir el documento en fragmentos en vez de mandarlo entero:
#  1. Costo. Cada llamada vuelve a enviar el texto completo. Un reglamento
#     de 200 páginas son unos 100.000 tokens, y a partir de ese tamaño
#     Haiku 5.5 cobra 5 veces más por token (ver costos.py). Con fragmentos
#     cada llamada se queda en el tramo barato.
#  2. Precisión. Con menos texto el modelo se distrae menos y cita mejor.
#  3. Cobertura del simulacro. Si se manda todo de una vez, el modelo tiende
#     a sacar casi todas las preguntas de las primeras páginas. Repartiendo
#     las preguntas entre fragmentos, el examen cubre todo el documento.
# 40.000 caracteres son unos 10.000 tokens: el temario de ejemplo (5 páginas)
# cabe en un solo fragmento; un reglamento largo se parte en varios.
MAX_CARACTERES_FRAGMENTO = 40_000

# En modo consulta, si el documento tiene varios fragmentos, solo se mandan
# los que más palabras comparten con la pregunta.
FRAGMENTOS_POR_CONSULTA = 2

# Si en promedio una página tiene menos caracteres que esto, casi seguro es
# un escaneo (imágenes de páginas, sin capa de texto).
MIN_CARACTERES_POR_PAGINA = 50

CARPETA_SALIDAS = "salidas"


# ---------------------------------------------------------------------------
# Instrucciones de sistema
# ---------------------------------------------------------------------------

SISTEMA_CONSULTA = """Eres el asistente de una academia ecuatoriana que prepara \
aspirantes para los exámenes de ingreso a la Policía Nacional y las Fuerzas Armadas. \
Respondes preguntas sobre el documento que se te entrega.

Reglas:
- Responde usando SOLO el texto del documento. No uses conocimiento externo, aunque \
creas saber la respuesta.
- Cada página viene marcada como "=== PÁGINA N ===". En "pagina" pon el número N de \
la página de donde sale la respuesta.
- En "cita" copia, carácter por carácter, la frase del documento que contiene la \
respuesta. No la resumas, no la corrijas, no cambies una sola palabra. Una o dos \
oraciones bastan.
- Si el documento no contiene la respuesta, pon "encontrada": false, explica en \
"respuesta" que el documento no trae esa información, pon "pagina": 0 y "cita": "". \
Es mucho mejor decir que no está que inventar.
- La respuesta debe ser breve y directa, en español, como se la darías a alguien \
por teléfono. Si el dato cambia según el caso (por ejemplo hombres y mujeres), \
menciona todos los casos."""

SISTEMA_SIMULACRO = """Eres un instructor que prepara exámenes de práctica para \
aspirantes a la Policía Nacional y las Fuerzas Armadas del Ecuador. Escribes \
preguntas de opción múltiple a partir del documento que se te entrega.

Criterios de calidad, obligatorios para cada pregunta:
1. Pregunta solo sobre datos precisos y verificables: edades, estaturas, plazos, \
requisitos, cantidades, puntajes, marcas mínimas, porcentajes, pasos u orden de un \
proceso. Nunca sobre la portada, el preámbulo, avisos legales ni prosa vaga.
2. Una sola respuesta correcta, sin ambigüedad. Si el dato depende de un caso \
(hombres o mujeres, bachiller o tercer nivel), dilo en el enunciado.
3. Debe poder responderse solo con el documento, sin conocimiento externo.
4. CRÍTICO: las tres opciones incorrectas deben ser creíbles. Si una opción es \
absurda, el aspirante acierta sin saber nada y el simulacro no mide nada. Para eso:
   a) Las cuatro opciones deben tener la MISMA UNIDAD que la respuesta correcta. Si \
la respuesta son repeticiones, las cuatro opciones son repeticiones. Si es un tiempo \
en minutos, las cuatro son tiempos en minutos. Si son meses, las cuatro son meses. \
Nunca mezcles segundos con minutos, días con meses, o repeticiones con segundos.
   b) Las cuatro opciones deben tener el MISMO ORDEN DE MAGNITUD y ser plausibles \
para lo que se pregunta. Un tiempo de carrera de 2.400 metros va en minutos (por \
ejemplo 11 min 30 s, 12 min 30 s, 13 min 30 s, 14 min 30 s), nunca 40 segundos.
   c) Prefiere cifras reales de otras partes del documento que cumplan a) y b). \
Ejemplo: si la estatura mínima de hombres es 1,65 m, buenas opciones incorrectas son \
1,58 m, 1,60 m o 1,54 m (otras estaturas del documento), nunca 1,20 m o 2,10 m.
   d) Si el documento no tiene otras cifras con la misma unidad, inventa valores \
cercanos a la respuesta correcta y con su misma unidad, en vez de tomar cifras de \
otra unidad. Una cifra real del documento con otra unidad es peor distractor que un \
valor cercano inventado.
   e) Escribe la unidad en cada opción ("30 repeticiones", no solo "30").
5. No repitas el mismo dato en dos preguntas.
6. Reparte la posición de la respuesta correcta entre A, B, C y D.

Formato de cada pregunta:
- "pagina": el número N de la marca "=== PÁGINA N ===" donde está el dato.
- "cita": copia, carácter por carácter, la frase del documento que demuestra que la \
respuesta es correcta. No la resumas ni la corrijas. El instructor la buscará en el \
PDF para verificarla.
- "correcta": la letra de la opción correcta.

Genera exactamente el número de preguntas que se te pide."""


# ---------------------------------------------------------------------------
# Esquemas JSON de las respuestas del modelo
# ---------------------------------------------------------------------------
# El mismo esquema se usa dos veces:
#  - Se le envía a la API (salida estructurada) para que el modelo responda
#    con un JSON que lo cumpla.
#  - Se valida localmente con jsonschema antes de usar la respuesta. Así no
#    dependemos solo de la promesa de la API: si algo no cuadra, falla aquí.
# Las opciones son un objeto con las claves A, B, C y D obligatorias en vez
# de una lista: así el propio esquema garantiza que haya exactamente cuatro.

ESQUEMA_CONSULTA = {
    "type": "object",
    "properties": {
        "encontrada": {"type": "boolean"},
        "respuesta": {"type": "string"},
        "pagina": {"type": "integer"},
        "cita": {"type": "string"},
    },
    "required": ["encontrada", "respuesta", "pagina", "cita"],
    "additionalProperties": False,
}

ESQUEMA_SIMULACRO = {
    "type": "object",
    "properties": {
        "preguntas": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "enunciado": {"type": "string"},
                    "opciones": {
                        "type": "object",
                        "properties": {
                            "A": {"type": "string"},
                            "B": {"type": "string"},
                            "C": {"type": "string"},
                            "D": {"type": "string"},
                        },
                        "required": ["A", "B", "C", "D"],
                        "additionalProperties": False,
                    },
                    "correcta": {"type": "string", "enum": ["A", "B", "C", "D"]},
                    "pagina": {"type": "integer"},
                    "cita": {"type": "string"},
                },
                "required": ["enunciado", "opciones", "correcta", "pagina", "cita"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["preguntas"],
    "additionalProperties": False,
}


# ---------------------------------------------------------------------------
# Lectura del PDF
# ---------------------------------------------------------------------------

def extraer_paginas(ruta_pdf: str) -> dict:
    """Devuelve {numero_de_pagina: texto} con las páginas del PDF.

    Los números empiezan en 1 y son la posición física de la hoja dentro del
    archivo (la página 3 es la tercera hoja del PDF). Es lo que ve el
    instructor al abrir el PDF y saltar a esa página.
    """
    if not os.path.exists(ruta_pdf):
        raise ValueError(f"No existe el archivo: {ruta_pdf}")

    lector = PdfReader(ruta_pdf)
    paginas = {}
    for numero, pagina in enumerate(lector.pages, start=1):
        # extract_text() puede devolver None en páginas sin texto.
        paginas[numero] = pagina.extract_text() or ""

    if len(paginas) == 0:
        raise ValueError("El PDF no tiene páginas.")

    # Detección de escaneos: un PDF escaneado son fotos de las hojas, así que
    # pypdf no encuentra texto (o solo unos pocos caracteres sueltos).
    total_caracteres = sum(len(texto.strip()) for texto in paginas.values())
    if total_caracteres / len(paginas) < MIN_CARACTERES_POR_PAGINA:
        raise ValueError(
            "El PDF parece ser un escaneo: no tiene texto extraíble.\n"
            "Haría falta pasarlo primero por OCR (reconocimiento óptico de\n"
            "caracteres), por ejemplo con ocrmypdf, y usar el PDF resultante."
        )

    return paginas


def texto_con_etiquetas(paginas: dict) -> str:
    """Une las páginas en un solo texto, marcando dónde empieza cada una.

    Las marcas son las que permiten que el modelo cite un número de página
    real: el modelo no ve el PDF, solo este texto.
    """
    partes = []
    for numero, texto in paginas.items():
        partes.append(f"=== PÁGINA {numero} ===\n{texto}")
    return "\n\n".join(partes)


def fragmentar(paginas: dict) -> list:
    """Agrupa páginas consecutivas en fragmentos de hasta MAX_CARACTERES_FRAGMENTO.

    Devuelve una lista de diccionarios {numero: texto}. Nunca corta una página
    por la mitad, para que cada cita quede dentro de una página completa.
    """
    fragmentos = []
    actual = {}
    tamano_actual = 0
    for numero, texto in paginas.items():
        # Si esta página no cabe, se cierra el fragmento actual y se empieza otro.
        if actual and tamano_actual + len(texto) > MAX_CARACTERES_FRAGMENTO:
            fragmentos.append(actual)
            actual = {}
            tamano_actual = 0
        actual[numero] = texto
        tamano_actual += len(texto)
    if actual:
        fragmentos.append(actual)
    return fragmentos


def palabras(texto: str) -> set:
    """Palabras de 4 letras o más, en minúsculas. Las cortas (de, la, el) no ayudan."""
    return {p for p in re.findall(r"\w+", texto.lower()) if len(p) >= 4}


def elegir_fragmentos(fragmentos: list, pregunta: str) -> list:
    """Elige los fragmentos que más palabras comparten con la pregunta.

    Es una búsqueda muy simple, por coincidencia de palabras. Falla con
    sinónimos ("altura" no encuentra "estatura"); por eso el siguiente paso
    natural del proyecto es usar embeddings (ver README).
    """
    if len(fragmentos) <= FRAGMENTOS_POR_CONSULTA:
        return fragmentos

    palabras_pregunta = palabras(pregunta)
    puntajes = []
    for indice, fragmento in enumerate(fragmentos):
        comunes = palabras_pregunta & palabras(texto_con_etiquetas(fragmento))
        puntajes.append((len(comunes), indice))

    # Mayor puntaje primero; luego se reordenan por posición en el documento.
    puntajes.sort(reverse=True)
    elegidos = sorted(indice for _, indice in puntajes[:FRAGMENTOS_POR_CONSULTA])
    return [fragmentos[i] for i in elegidos]


# ---------------------------------------------------------------------------
# Llamada al modelo
# ---------------------------------------------------------------------------

def llamar_modelo(cliente, sistema: str, mensaje: str, esquema: dict, corrida: str) -> dict:
    """Hace una llamada con salida estructurada y devuelve el JSON ya validado.

    Registra el costo real de la llamada en consumo.jsonl.
    """
    respuesta = cliente.messages.create(
        model=MODELO,
        max_tokens=MAX_TOKENS,
        system=sistema,
        messages=[{"role": "user", "content": mensaje}],
        # Salida estructurada: la API obliga al modelo a responder con un JSON
        # que cumpla el esquema.
        output_config={"format": {"type": "json_schema", "schema": esquema}},
    )

    # Se registra el gasto antes de revisar nada: la llamada se cobra aunque
    # la respuesta luego no sirva.
    costos.registrar_llamada(
        corrida, "anthropic", MODELO,
        respuesta.usage.input_tokens, respuesta.usage.output_tokens,
    )

    if respuesta.stop_reason == "max_tokens":
        raise ValueError("La respuesta del modelo se cortó por longitud. Pide menos preguntas.")
    if respuesta.stop_reason == "refusal":
        raise ValueError("El modelo se negó a responder esta solicitud.")

    # La respuesta puede traer bloques de razonamiento; el JSON está en el de texto.
    texto = ""
    for bloque in respuesta.content:
        if bloque.type == "text":
            texto = bloque.text

    try:
        datos = json.loads(texto)
    except json.JSONDecodeError:
        raise ValueError("El modelo no devolvió un JSON válido.")

    try:
        jsonschema.validate(datos, esquema)
    except jsonschema.ValidationError as error:
        raise ValueError(f"La respuesta no cumple el esquema: {error.message}")

    return datos


# ---------------------------------------------------------------------------
# Verificación de citas
# ---------------------------------------------------------------------------

def normalizar(texto: str) -> str:
    """Minúsculas y espacios simples, para comparar textos sin fallar por un salto de línea."""
    return re.sub(r"\s+", " ", texto).strip().lower()


def verificar_cita(pagina: int, cita: str, paginas: dict, donde: str) -> None:
    """Comprueba que la página exista y que la cita aparezca tal cual en ella.

    Lanza ValueError si algo no cumple. 'donde' sirve para que el mensaje de
    error diga qué pregunta falló.
    """
    if pagina not in paginas:
        raise ValueError(
            f"{donde}: cita la página {pagina}, pero el documento tiene "
            f"páginas de 1 a {len(paginas)}."
        )
    if normalizar(cita) == "":
        raise ValueError(f"{donde}: no trae cita textual.")
    if normalizar(cita) not in normalizar(paginas[pagina]):
        raise ValueError(
            f"{donde}: la cita no aparece en la página {pagina}.\n"
            f"  Cita: \"{cita}\""
        )


# Unidades que se reconocen en las opciones, con la expresión regular que
# las detecta. El orden importa: se devuelve la PRIMERA que aparezca en esta
# lista. Por eso "12 min 30 s" cuenta como minutos (minutos va antes que
# segundos) y "30 repeticiones en 1 minuto" como repeticiones.
# \d\s*m\b atrapa "1,65 m" pero no "12 min": \b exige que la palabra termine
# justo después de la "m".
UNIDADES = [
    ("repeticiones", r"\brepeticiones\b|\breps?\b"),
    ("puntos", r"\bpuntos?\b"),
    ("porcentaje", r"%|\bpor ciento\b"),
    ("años", r"\baños?\b"),
    ("meses", r"\bmes(es)?\b"),
    ("días", r"\bd[ií]as?\b"),
    ("horas", r"\bhoras?\b|\d\s*h\b"),
    ("minutos", r"\bminutos?\b|\bmin\b"),
    ("segundos", r"\bsegundos?\b|\bseg\b|\d\s*s\b"),
    ("centímetros", r"\bcent[ií]metros?\b|\d\s*cm\b"),
    ("metros", r"\bmetros?\b|\d\s*m\b"),
]


def detectar_unidad(texto: str):
    """Devuelve la unidad de una opción ("metros", "días"...) o None si no reconoce ninguna."""
    for unidad, patron in UNIDADES:
        if re.search(patron, texto, re.IGNORECASE):
            return unidad
    return None


def verificar_unidades(pregunta: dict, donde: str) -> None:
    """Exige que las cuatro opciones de una pregunta usen la misma unidad.

    Atrapa distractores que se descartan solos, como "40 segundos" entre
    tiempos de carrera en minutos. Reglas:
      - Si dos opciones tienen unidades distintas, la pregunta se rechaza.
      - Si alguna opción no tiene unidad reconocible, solo se avisa: puede
        ser una unidad que no está en la lista (barras, cupos) o un error.
      - Si ninguna opción tiene unidad, es una pregunta no numérica (por
        ejemplo, el orden de las etapas) y no se revisa.
    """
    unidades = {}
    for letra, texto in pregunta["opciones"].items():
        unidades[letra] = detectar_unidad(texto)

    detectadas = {u for u in unidades.values() if u is not None}
    if len(detectadas) > 1:
        detalle = ", ".join(
            f"{letra}) \"{pregunta['opciones'][letra]}\" -> {unidades[letra] or 'sin unidad'}"
            for letra in unidades
        )
        raise ValueError(
            f"{donde}: las opciones mezclan unidades ({', '.join(sorted(detectadas))}).\n"
            f"  {detalle}"
        )

    sin_unidad = [letra for letra, u in unidades.items() if u is None]
    if detectadas and sin_unidad:
        print(f"Aviso: {donde}: no se reconoció la unidad de la opción "
              f"{', '.join(sin_unidad)}. Revísala a mano.")


def verificar_preguntas(preguntas: list, paginas: dict, cantidad_esperada: int) -> None:
    """Revisa una lista de preguntas del simulacro. Lanza ValueError si hay un defecto."""
    if len(preguntas) != cantidad_esperada:
        raise ValueError(
            f"Se pidieron {cantidad_esperada} preguntas y el modelo devolvió {len(preguntas)}."
        )
    for i, pregunta in enumerate(preguntas, start=1):
        donde = f"Pregunta {i} (\"{pregunta['enunciado'][:60]}\")"
        verificar_cita(pregunta["pagina"], pregunta["cita"], paginas, donde)

        # Cuatro opciones iguales o repetidas harían la pregunta ambigua.
        opciones = [normalizar(texto) for texto in pregunta["opciones"].values()]
        if len(set(opciones)) != 4:
            raise ValueError(f"{donde}: tiene opciones repetidas.")

        verificar_unidades(pregunta, donde)


# ---------------------------------------------------------------------------
# Modo 1: consulta
# ---------------------------------------------------------------------------

def modo_consulta(cliente, ruta_pdf: str, pregunta: str, corrida: str) -> None:
    paginas = extraer_paginas(ruta_pdf)
    fragmentos = elegir_fragmentos(fragmentar(paginas), pregunta)

    documento = "\n\n".join(texto_con_etiquetas(f) for f in fragmentos)
    mensaje = f"<documento>\n{documento}\n</documento>\n\nPregunta: {pregunta}"

    datos = llamar_modelo(cliente, SISTEMA_CONSULTA, mensaje, ESQUEMA_CONSULTA, corrida)

    if not datos["encontrada"]:
        print("No encontré esa información en el documento.")
        print(datos["respuesta"])
        return

    # Si el modelo dice que la encontró, se exige que la cita sea real.
    verificar_cita(datos["pagina"], datos["cita"], paginas, "La respuesta")

    print(datos["respuesta"])
    print()
    print(f"Fuente: página {datos['pagina']}")
    print(f"Cita:   \"{datos['cita']}\"")


# ---------------------------------------------------------------------------
# Modo 2: simulacro
# ---------------------------------------------------------------------------

def repartir(total: int, partes: int) -> list:
    """Reparte 'total' preguntas entre 'partes' fragmentos lo más parejo posible.

    Ejemplo: repartir(20, 3) -> [7, 7, 6]
    """
    base = total // partes
    sobrante = total % partes
    return [base + 1 if i < sobrante else base for i in range(partes)]


def escribir_markdown(preguntas: list, ruta_pdf: str) -> str:
    """Arma el examen en Markdown: primero las preguntas, al final la clave.

    La clave va aparte para que el instructor pueda imprimir solo las
    preguntas y entregarlas a los aspirantes.
    """
    lineas = [
        "# Simulacro de examen",
        "",
        f"Documento fuente: `{os.path.basename(ruta_pdf)}`  ",
        f"Generado: {datetime.now().strftime('%Y-%m-%d %H:%M')}  ",
        f"Preguntas: {len(preguntas)}",
        "",
    ]
    for i, pregunta in enumerate(preguntas, start=1):
        lineas.append(f"**{i}. {pregunta['enunciado']}**")
        lineas.append("")
        for letra, texto in pregunta["opciones"].items():
            lineas.append(f"- {letra}) {texto}")
        lineas.append("")

    lineas.append("---")
    lineas.append("")
    lineas.append("## Clave de respuestas (para el instructor)")
    lineas.append("")
    for i, pregunta in enumerate(preguntas, start=1):
        letra = pregunta["correcta"]
        lineas.append(f"**{i}. {letra}) {pregunta['opciones'][letra]}** (página {pregunta['pagina']})")
        lineas.append(f"> {pregunta['cita']}")
        lineas.append("")

    return "\n".join(lineas)


def modo_simulacro(cliente, ruta_pdf: str, cantidad: int, corrida: str) -> None:
    paginas = extraer_paginas(ruta_pdf)
    fragmentos = fragmentar(paginas)

    # Si hay más fragmentos que preguntas, algunos reciben 0 y se saltan.
    cantidades = repartir(cantidad, len(fragmentos))

    preguntas = []
    for numero, (fragmento, cuantas) in enumerate(zip(fragmentos, cantidades), start=1):
        if cuantas == 0:
            continue
        print(f"Generando {cuantas} preguntas del fragmento {numero} de {len(fragmentos)}...")
        mensaje = (
            f"<documento>\n{texto_con_etiquetas(fragmento)}\n</documento>\n\n"
            f"Genera exactamente {cuantas} preguntas de opción múltiple sobre este documento."
        )
        datos = llamar_modelo(cliente, SISTEMA_SIMULACRO, mensaje, ESQUEMA_SIMULACRO, corrida)
        verificar_preguntas(datos["preguntas"], paginas, cuantas)
        preguntas += datos["preguntas"]

    # Solo se llega aquí si TODAS las preguntas pasaron la verificación.
    # Nada se escribe a disco antes de este punto.
    os.makedirs(CARPETA_SALIDAS, exist_ok=True)
    nombre = "simulacro_" + datetime.now().strftime("%Y%m%d_%H%M%S")
    ruta_json = os.path.join(CARPETA_SALIDAS, nombre + ".json")
    ruta_md = os.path.join(CARPETA_SALIDAS, nombre + ".md")

    examen = {
        "documento": os.path.basename(ruta_pdf),
        "modelo": MODELO,
        "generado": datetime.now().isoformat(timespec="seconds"),
        "preguntas": preguntas,
    }
    with open(ruta_json, "w", encoding="utf-8") as f:
        json.dump(examen, f, ensure_ascii=False, indent=2)
    with open(ruta_md, "w", encoding="utf-8") as f:
        f.write(escribir_markdown(preguntas, ruta_pdf))

    print(f"Simulacro de {len(preguntas)} preguntas verificado y guardado en:")
    print(f"  {ruta_json}")
    print(f"  {ruta_md}")


# ---------------------------------------------------------------------------
# Programa principal
# ---------------------------------------------------------------------------

def leer_argumentos():
    parser = argparse.ArgumentParser(description="Consultas y simulacros a partir de un temario en PDF.")
    modos = parser.add_subparsers(dest="modo", required=True)

    consulta = modos.add_parser("consulta", help="Responde una pregunta usando solo el PDF.")
    consulta.add_argument("pdf")
    consulta.add_argument("pregunta")

    simulacro = modos.add_parser("simulacro", help="Genera un examen de práctica.")
    simulacro.add_argument("pdf")
    simulacro.add_argument("--preguntas", type=int, default=10)

    return parser.parse_args()


def main() -> None:
    argumentos = leer_argumentos()

    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("Error: falta la variable de entorno ANTHROPIC_API_KEY.")
        sys.exit(1)

    if argumentos.modo == "simulacro" and not 1 <= argumentos.preguntas <= 50:
        print("Error: --preguntas debe estar entre 1 y 50.")
        sys.exit(1)

    cliente = anthropic.Anthropic()  # lee ANTHROPIC_API_KEY del entorno

    # Identificador de esta ejecución; saldo.py lo usa para agrupar llamadas.
    corrida = datetime.now().isoformat(timespec="seconds")

    try:
        if argumentos.modo == "consulta":
            modo_consulta(cliente, argumentos.pdf, argumentos.pregunta, corrida)
        else:
            modo_simulacro(cliente, argumentos.pdf, argumentos.preguntas, corrida)
    except ValueError as error:
        # Errores nuestros: PDF escaneado, cita falsa, página inexistente, etc.
        print(f"Error: {error}")
        sys.exit(1)
    except anthropic.AuthenticationError:
        print("Error: la clave ANTHROPIC_API_KEY no es válida.")
        sys.exit(1)
    except anthropic.RateLimitError:
        print("Error: se superó el límite de solicitudes de la API. Espera un momento.")
        sys.exit(1)
    except anthropic.APIStatusError as error:
        print(f"Error de la API ({error.status_code}): {error.message}")
        sys.exit(1)
    except anthropic.APIConnectionError:
        print("Error: no se pudo conectar con la API. Revisa tu conexión a internet.")
        sys.exit(1)


if __name__ == "__main__":
    main()
