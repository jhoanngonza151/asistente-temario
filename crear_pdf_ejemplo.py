"""
crear_pdf_ejemplo.py
--------------------
Genera datos/temario_ejemplo.pdf: un temario FICTICIO de ingreso a una
institución de seguridad, para probar asistente_temario.py sin depender de
un documento oficial.

El contenido está lleno de cifras a propósito (edades, estaturas, marcas,
plazos, porcentajes). Así el simulacro tiene datos verificables sobre los
cuales preguntar, y cifras parecidas entre sí para usar como opciones
incorrectas creíbles.

Uso:
    python crear_pdf_ejemplo.py
"""

import os

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table

CARPETA = "datos"
ARCHIVO = os.path.join(CARPETA, "temario_ejemplo.pdf")

estilos = getSampleStyleSheet()
TITULO = estilos["Title"]
SUBTITULO = estilos["Heading2"]
NORMAL = estilos["BodyText"]


def pie_de_pagina(canvas, doc):
    """Dibuja el número de página y el aviso de documento ficticio en cada hoja."""
    canvas.setFont("Helvetica", 8)
    canvas.drawString(2 * cm, 1.2 * cm, "Documento de ejemplo - no oficial")
    canvas.drawRightString(19 * cm, 1.2 * cm, f"Página {doc.page}")


def parrafos(*textos) -> list:
    """Convierte varios textos en párrafos con un pequeño espacio entre ellos."""
    elementos = []
    for texto in textos:
        elementos.append(Paragraph(texto, NORMAL))
        elementos.append(Spacer(1, 0.2 * cm))
    return elementos


def contenido() -> list:
    """Devuelve la lista de elementos (párrafos, tablas, saltos) del PDF."""
    e = []

    # ---------------- Página 1: portada ----------------
    e.append(Spacer(1, 4 * cm))
    e.append(Paragraph("DOCUMENTO DE EJEMPLO - NO OFICIAL", TITULO))
    e.append(Spacer(1, 1 * cm))
    e.append(Paragraph("Instituto Nacional de Formación en Seguridad (INFS)", TITULO))
    e.append(Paragraph("Temario y requisitos del proceso de admisión de aspirantes", SUBTITULO))
    e.append(Paragraph("Convocatoria 2027", SUBTITULO))
    e.append(Spacer(1, 2 * cm))
    e += parrafos(
        "<b>Aviso:</b> este documento es ficticio. Fue generado automáticamente "
        "para demostrar una herramienta de software. La institución, las cifras y "
        "los plazos son inventados y no corresponden a ningún proceso real de la "
        "Policía Nacional, las Fuerzas Armadas ni ninguna otra entidad.",
        "Para requisitos reales, consulte siempre la convocatoria oficial publicada "
        "por la institución correspondiente.",
    )
    e.append(PageBreak())

    # ---------------- Página 2: requisitos generales ----------------
    e.append(Paragraph("Capítulo 1. Requisitos generales", SUBTITULO))
    e += parrafos(
        "<b>Artículo 1. Nacionalidad.</b> El aspirante deberá ser ecuatoriano de "
        "nacimiento y estar en goce de sus derechos de ciudadanía.",
        "<b>Artículo 2. Edad.</b> Los aspirantes con título de bachiller deberán "
        "tener entre 18 y 24 años cumplidos a la fecha de cierre de inscripciones. "
        "Los aspirantes con título de tercer nivel podrán postular hasta los 28 años "
        "cumplidos.",
        "<b>Artículo 3. Estatura.</b> La estatura mínima, medida sin calzado, es de "
        "1,65 metros para hombres y 1,58 metros para mujeres. Los aspirantes "
        "pertenecientes a pueblos y nacionalidades indígenas, afroecuatorianos y "
        "montubios acreditados tendrán una estatura mínima de 1,60 metros para "
        "hombres y 1,54 metros para mujeres.",
        "<b>Artículo 4. Estado civil.</b> El aspirante deberá ser soltero, no "
        "mantener unión de hecho registrada y no tener hijos a su cargo. Esta "
        "condición deberá mantenerse durante todo el período de formación, que "
        "tiene una duración de 24 meses.",
        "<b>Artículo 5. Índice de masa corporal.</b> El índice de masa corporal "
        "deberá estar entre 18,5 y 27,0.",
        "<b>Artículo 6. Formación académica.</b> Se exige título de bachiller "
        "registrado en el Ministerio de Educación, con un promedio de grado mínimo "
        "de 8,00 sobre 10.",
        "<b>Artículo 7. Antecedentes.</b> El aspirante no deberá registrar "
        "antecedentes penales ni haber sido dado de baja de otra institución de "
        "seguridad en los últimos 5 años.",
        "<b>Artículo 8. Tatuajes.</b> No se admiten tatuajes visibles con el "
        "uniforme de diario. Los tatuajes en zonas cubiertas no podrán superar los "
        "10 centímetros en su lado más largo.",
    )
    e.append(PageBreak())

    # ---------------- Página 3: pruebas físicas ----------------
    e.append(Paragraph("Capítulo 2. Pruebas físicas", SUBTITULO))
    e += parrafos(
        "<b>Artículo 9.</b> Las pruebas físicas se rinden en un solo día y en el "
        "orden de la siguiente tabla. Cada prueba se califica sobre 20 puntos y el "
        "puntaje mínimo para aprobar el componente físico es de 70 puntos sobre "
        "100. No alcanzar la marca mínima en cualquiera de las pruebas significa "
        "reprobar el componente completo.",
    )
    tabla = Table(
        [
            ["Prueba", "Marca mínima hombres", "Marca mínima mujeres"],
            ["Carrera de 2.400 metros", "12 min 30 s", "14 min 30 s"],
            ["Flexiones de pecho en 1 minuto", "30 repeticiones", "20 repeticiones"],
            ["Abdominales en 1 minuto", "35 repeticiones", "30 repeticiones"],
            ["Natación 25 metros estilo libre", "40 segundos", "50 segundos"],
            ["Barras / suspensión en barra", "6 barras", "30 segundos"],
        ],
        colWidths=[6.5 * cm, 4.5 * cm, 4.5 * cm],
    )
    tabla.setStyle([
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.5, "grey"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
    ])
    e.append(tabla)
    e.append(Spacer(1, 0.4 * cm))
    e += parrafos(
        "<b>Artículo 10.</b> Entre una prueba y la siguiente habrá un descanso "
        "mínimo de 10 minutos. El aspirante que no se presente a la hora "
        "convocada quedará descalificado, sin posibilidad de reprogramación.",
        "<b>Artículo 11.</b> El aspirante tendrá un único intento en cada prueba, "
        "salvo en natación, donde se permiten 2 intentos.",
        "<b>Artículo 12.</b> Antes de las pruebas físicas el aspirante deberá "
        "presentar un certificado médico de aptitud deportiva emitido con no más "
        "de 30 días de anticipación.",
    )
    e.append(PageBreak())

    # ---------------- Página 4: pruebas académicas y psicológicas ----------------
    e.append(Paragraph("Capítulo 3. Pruebas académicas y psicológicas", SUBTITULO))
    e += parrafos(
        "<b>Artículo 13. Examen académico.</b> El examen consta de 100 preguntas de "
        "opción múltiple distribuidas así: 30 de razonamiento verbal, 30 de "
        "razonamiento numérico, 20 de razonamiento abstracto y 20 de conocimientos "
        "generales sobre historia y Constitución del Ecuador.",
        "<b>Artículo 14.</b> El examen académico tiene una duración de 120 minutos "
        "y se califica sobre 1.000 puntos. El puntaje mínimo para aprobar es de "
        "700 puntos. Las respuestas incorrectas no restan puntos.",
        "<b>Artículo 15. Evaluación psicológica.</b> Comprende un test de "
        "personalidad de 180 ítems y una entrevista individual de 20 minutos con "
        "un psicólogo clínico. El resultado es APTO o NO APTO.",
        "<b>Artículo 16. Examen médico y toxicológico.</b> Incluye examen de agudeza "
        "visual, con un mínimo de 20/30 en cada ojo sin corrección, audiometría, "
        "radiografía de tórax y prueba toxicológica. Un resultado positivo en la "
        "prueba toxicológica implica la exclusión definitiva del proceso.",
        "<b>Artículo 17. Puntaje final.</b> El puntaje final de cada aspirante se "
        "calcula con la siguiente ponderación: pruebas físicas 40%, examen "
        "académico 35%, evaluación psicológica 15% y entrevista personal 10%.",
    )
    e.append(PageBreak())

    # ---------------- Página 5: etapas y plazos ----------------
    e.append(Paragraph("Capítulo 4. Etapas del proceso y plazos", SUBTITULO))
    e += parrafos(
        "<b>Artículo 18.</b> El proceso de admisión se desarrolla en las siguientes "
        "etapas, en este orden:",
        "1. Inscripción en línea, durante un plazo de 15 días calendario.<br/>"
        "2. Validación documental, en un plazo máximo de 10 días hábiles.<br/>"
        "3. Pruebas físicas.<br/>"
        "4. Examen académico.<br/>"
        "5. Evaluación psicológica.<br/>"
        "6. Examen médico y toxicológico.<br/>"
        "7. Entrevista personal.<br/>"
        "8. Publicación de resultados y llamamiento a formación.",
        "<b>Artículo 19.</b> Los resultados de cada etapa se publicarán en un plazo "
        "máximo de 48 horas después de concluida la etapa. Solo los aspirantes "
        "aprobados en una etapa pasan a la siguiente.",
        "<b>Artículo 20. Apelaciones.</b> El aspirante podrá apelar un resultado "
        "dentro de los 3 días hábiles siguientes a su publicación. La comisión "
        "de apelaciones responderá en un plazo de 5 días hábiles y su decisión es "
        "definitiva.",
        "<b>Artículo 21. Cupos.</b> Para la convocatoria 2027 se ofertan 1.200 "
        "cupos, de los cuales el 15% se reserva para mujeres y el 5% para "
        "aspirantes de pueblos y nacionalidades.",
        "<b>Artículo 22. Costo.</b> La inscripción y todas las pruebas son "
        "gratuitas. Ninguna persona está autorizada a cobrar valores por "
        "garantizar el ingreso.",
    )
    return e


def main() -> None:
    os.makedirs(CARPETA, exist_ok=True)
    documento = SimpleDocTemplate(
        ARCHIVO,
        pagesize=A4,
        title="Temario de ejemplo - no oficial",
        author="Documento generado para demostración",
    )
    documento.build(contenido(), onFirstPage=pie_de_pagina, onLaterPages=pie_de_pagina)
    print(f"PDF creado: {ARCHIVO}")


if __name__ == "__main__":
    main()
