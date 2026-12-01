# Asistente de temario con IA

Herramienta de línea de comandos para una academia que prepara aspirantes a
los exámenes de ingreso a la Policía Nacional y las Fuerzas Armadas. Lee el
PDF de un reglamento o temario y hace dos cosas:

- **Consulta:** responde preguntas como "¿cuál es la estatura mínima?"
  usando solo el PDF, con el número de página y la cita textual. Si la
  respuesta no está en el documento, lo dice en vez de inventarla.
- **Simulacro:** genera un examen de práctica de opción múltiple. Cada
  pregunta trae la página y la frase exacta del documento que justifica la
  respuesta, para que el instructor pueda verificarla en segundos.

Nada de lo que responde el modelo se muestra ni se guarda sin verificarlo
antes: el programa comprueba que la página citada exista y que la cita
aparezca de verdad, palabra por palabra, en esa página.

## Qué hace

### Modo 1: consulta

El caso de uso es la persona que contesta el teléfono en la academia y
repite las mismas respuestas todos los días.

```
python asistente_temario.py consulta datos/temario_ejemplo.pdf "cual es la estatura minima"
```

Salida real:

```
La estatura mínima, medida sin calzado, es de 1,65 metros para hombres y 1,58 metros para mujeres. Para aspirantes indígenas, afroecuatorianos y montubios acreditados es de 1,60 metros para hombres y 1,54 metros para mujeres.

Fuente: página 2
Cita:   "La estatura mínima, medida sin calzado, es de 1,65 metros para hombres y 1,58 metros para mujeres."
```

La respuesta incluye los dos casos que trae el documento (general y
pueblos y nacionalidades). La cita se comprobó contra el texto de la
página 2 antes de mostrarse.

Cuando el documento no trae el dato, lo dice en vez de inventarlo:

```
python asistente_temario.py consulta datos/temario_ejemplo.pdf "¿cuánto es el sueldo durante la formación?"
```

Salida real:

```
No encontré esa información en el documento.
El documento no trae información sobre el sueldo durante la formación. Solo menciona que la formación dura 24 meses y que el estado civil debe mantenerse durante todo ese período.
```

### Modo 2: simulacro

```
python asistente_temario.py simulacro datos/temario_ejemplo.pdf --preguntas 20
```

```
Generando 20 preguntas del fragmento 1 de 1...
Simulacro de 20 preguntas verificado y guardado en:
  salidas\simulacro_20261201_164743.json
  salidas\simulacro_20261201_164743.md
```

Guarda dos archivos en `salidas/`:

- `simulacro_AAAAMMDD_HHMMSS.json`: la estructura completa (enunciado,
  opciones, letra correcta, página y cita de cada pregunta).
- `simulacro_AAAAMMDD_HHMMSS.md`: el examen listo para imprimir, con las
  preguntas primero y la clave de respuestas al final, para entregar solo
  la primera parte a los aspirantes.

Fragmento del `.md` generado:

```markdown
**1. ¿Entre qué edades deben estar los aspirantes con título de bachiller a la fecha de cierre de inscripciones?**

- A) entre 18 y 28 años
- B) entre 18 y 24 años
- C) entre 24 y 28 años
- D) entre 18 y 27 años

**2. ¿Cuál es la estatura mínima, medida sin calzado, para hombres aspirantes pertenecientes a pueblos y nacionalidades indígenas acreditados?**

- A) 1,65 m
- B) 1,54 m
- C) 1,58 m
- D) 1,60 m

**16. ¿Qué porcentaje del puntaje final corresponde a las pruebas físicas?**

- A) 40%
- B) 35%
- C) 15%
- D) 10%

...

## Clave de respuestas (para el instructor)

**1. B) entre 18 y 24 años** (página 2)
> Los aspirantes con título de bachiller deberán tener entre 18 y 24 años

**2. D) 1,60 m** (página 2)
> tendrán una estatura mínima de 1,60 metros para hombres y 1,54 metros para mujeres.

**16. A) 40%** (página 4)
> pruebas físicas 40%,
```

Los distractores de la pregunta 2 son las otras estaturas del documento
(1,65, 1,58 y 1,54 m). Así es un buen distractor: para acertar hay que
saber qué estatura corresponde a cada caso.

### El documento de ejemplo

`datos/temario_ejemplo.pdf` es un temario **ficticio** de 5 páginas,
generado con `crear_pdf_ejemplo.py`. La portada dice claramente que es un
documento de ejemplo, no oficial. Tiene requisitos de edad, estatura,
estado civil, pruebas físicas con marcas mínimas, examen académico,
etapas del proceso y plazos. Está lleno de cifras parecidas entre sí a
propósito (1,65 / 1,60 / 1,58 / 1,54 metros, por ejemplo), para que el
simulacro tenga opciones incorrectas creíbles.

## Cómo evita inventar

Un asistente que inventa un requisito es peor que no tener asistente: el
aspirante se presenta sin cumplirlo. Por eso hay tres capas:

1. **La instrucción de sistema** le pide al modelo responder solo con el
   documento, copiar la cita sin cambiarla y decir "no está" cuando no lo
   encuentre.
2. **Salida estructurada.** El modelo debe responder con un JSON que cumpla
   un esquema definido en el código. Ese mismo esquema se valida otra vez
   localmente con `jsonschema` antes de usar la respuesta.
3. **Verificación de citas en Python.** Para cada respuesta y cada pregunta:
   - el número de página tiene que existir en el PDF;
   - la cita tiene que aparecer, tal cual, en el texto de esa página
     (solo se ignoran mayúsculas y saltos de línea);
   - en el simulacro, además, las cuatro opciones deben ser distintas, usar
     la misma unidad (ver *Decisiones de diseño*), y el número de preguntas
     debe ser el pedido.

Si una sola pregunta falla, el programa se detiene con un mensaje claro y
**no guarda nada**. Es preferible volver a correrlo que entregar a un
instructor un examen con una pregunta defectuosa. Ejemplo de error:

```
Error: Pregunta 1 ("¿Cuál es la estatura mínima para hombres?"): la cita no aparece en la página 2.
  Cita: "La estatura mínima es 1,70 metros"
```

### Calidad de las preguntas

La instrucción de sistema del simulacro exige:

- Preguntar solo sobre datos precisos y verificables (edades, estaturas,
  plazos, requisitos, cantidades, pasos de un proceso), nunca sobre la
  portada ni sobre prosa vaga.
- Una sola respuesta correcta, sin ambigüedad.
- Que se pueda responder solo con el documento.
- **Opciones incorrectas creíbles**, tomadas de otras cifras del mismo
  documento. Si la estatura mínima es 1,65 y las otras opciones son 1,20 y
  2,10, el aspirante acierta sin saber nada y el simulacro no mide nada.

El código solo puede verificar una parte de este último criterio: que las
cuatro opciones usen la misma unidad. Que sean plausibles sigue siendo algo
que el instructor debe revisar a ojo.

## Cómo funciona

1. **Extracción:** `pypdf` saca el texto de cada página y se etiqueta con
   `=== PÁGINA N ===`. El modelo nunca ve el PDF, solo ese texto; las
   etiquetas son lo que le permite citar páginas reales.
2. **PDF escaneado:** si las páginas casi no tienen texto, es un escaneo
   (fotos de las hojas). El programa avisa que hace falta OCR en vez de
   mandar un documento vacío al modelo.
3. **Fragmentos:** si el documento pasa de 40.000 caracteres, se parte en
   grupos de páginas completas. Las razones están comentadas en el código:
   costo (cada llamada reenvía el texto, y sobre 100.000 tokens el precio se
   multiplica por 5), precisión, y cobertura del simulacro (las preguntas se
   reparten entre todos los fragmentos para que no salgan todas de las
   primeras páginas).
4. **Consulta con varios fragmentos:** se mandan solo los 2 fragmentos que
   más palabras comparten con la pregunta.
5. **Llamada al modelo** (`claude-haiku-5-5`) con salida estructurada, y
   verificación de lo que devuelve.

## Control de costos

Igual que en el proyecto del agente de inventario: cada llamada se
registra en `consumo.jsonl` con los tokens que **la propia API reporta**
(`response.usage`), y `saldo.py` muestra el gasto acumulado sin llamar a
ninguna API. `costos.py` y `saldo.py` son los mismos de ese proyecto.

```
python saldo.py
```

Salida real después de una consulta y un simulacro de 20 preguntas:

```
Saldo inicial:          $5.0000
Total gastado:          $0.0084
Saldo restante:         $4.9916
Llamadas registradas:   2
Corridas registradas:   2
Costo promedio/corrida: $0.0042
Consumido:              [------------------------------] 0.17%
```

La consulta costó $0.0004 y el simulacro de 20 preguntas, $0.008.

## Decisiones de diseño

### Distractores que mezclaban unidades

**El defecto.** La primera versión pasaba todas las validaciones, pero al
correr un simulacro de 20 preguntas con el modelo real, unas 6 tenían
opciones incorrectas que se descartaban solas. Ejemplos de esa salida:

| Pregunta | Opciones generadas | Problema |
|---|---|---|
| Carrera de 2.400 metros | 14 min 30 s, 12 min 30 s, **40 segundos**, **30 segundos** | Nadie corre 2.400 m en 40 segundos |
| Flexiones de pecho en 1 minuto | 20, 30, 35 repeticiones, **30 segundos** | Las repeticiones no se miden en segundos |
| Duración del período de formación | 24 meses, **5 años**, **48 horas**, **15 días calendario** | Cuatro unidades distintas |

**Diagnóstico.** El modelo cumplió al pie de la letra la instrucción de
usar cifras reales del documento, pero las sacó de todo el documento sin
fijarse en que la unidad y la magnitud tuvieran sentido para la pregunta.
Fue un error de intención, no de formato: el JSON era válido y las citas
eran reales, así que ninguna validación lo detectaba.

**Corrección en dos niveles:**

1. **Instrucción.** La instrucción de sistema ahora exige que las cuatro
   opciones tengan la *misma unidad* y el *mismo orden de magnitud* que la
   correcta, con ejemplos de lo que está prohibido. Además deja claro el
   orden de prioridades: si el documento no tiene otra cifra con la misma
   unidad, es mejor inventar un valor cercano que tomar una cifra real con
   otra unidad. La regla anterior ("usa cifras reales") era la que empujaba
   al modelo a cometer el error.
2. **Validación.** `verificar_unidades()` detecta con expresiones regulares
   la unidad de cada opción (segundos, minutos, horas, días, meses, años,
   metros, centímetros, repeticiones, puntos y porcentaje) y rechaza la
   pregunta si aparecen dos unidades distintas:

   ```
   Error: Pregunta 4 ("..."): las opciones mezclan unidades (repeticiones, segundos).
     A) "20 repeticiones" -> repeticiones, B) "30 repeticiones" -> repeticiones, C) "35 repeticiones" -> repeticiones, D) "30 segundos" -> segundos
   ```

   Si alguna opción no tiene una unidad reconocible (por ejemplo "6
   barras"), el programa no falla: muestra un aviso para revisarla a mano.
   Si ninguna opción tiene unidad, es una pregunta no numérica (por
   ejemplo, el orden de las etapas) y no se revisa.

La instrucción busca que el error no ocurra, y la validación lo atrapa si
ocurre de todos modos. Aplicada a aquel simulacro real, la validación
rechaza 9 de las 20 preguntas: las 6 de unidades evidentemente absurdas y
3 que mezclan plazos en horas con plazos en días ("48 horas" frente a "3
días hábiles"). Estas últimas son discutibles, pero se decidió ser
estrictos: es preferible regenerar el examen que dejar pasar una opción
que el aspirante pueda descartar por la unidad.

**Resultado.** Con la instrucción corregida se generó un simulacro nuevo de
20 preguntas con el modelo real. Pasó la validación de unidades a la
primera, sin ningún rechazo, y la revisión manual de las 20 preguntas
confirmó que todas tienen opciones coherentes. Antes y después de las
mismas preguntas:

| Pregunta | Antes | Después |
|---|---|---|
| Carrera de 2.400 m (hombres) | 14 min 30 s / 12 min 30 s / **40 segundos** / **30 segundos** | 11 min 30 s / 12 min 30 s / 13 min 30 s / 14 min 30 s |
| Flexiones de pecho en 1 minuto (mujeres) | 20 / 30 / 35 repeticiones / **30 segundos** | 30 / 25 / 35 / 20 repeticiones |
| Duración del período de formación | 24 meses / **5 años** / **48 horas** / **15 días calendario** | 24 / 18 / 30 / 36 meses |

En la pregunta sobre la estatura mínima de mujeres de pueblos y
nacionalidades, las opciones son 1,54 / **1,56** / 1,60 / 1,58 metros. Tres
son cifras reales del documento, pero **1,56 metros no aparece en él**: el
modelo lo inventó a propósito para completar cuatro opciones, siguiendo la
regla de preferir un valor cercano y plausible antes que una cifra real con
otra unidad. Lo mismo pasa con la carrera: "11 min 30 s" y "13 min 30 s"
no están en el documento.

Esto tiene un costo: ahora muchos distractores son valores inventados en
lugar de cifras reales del documento. Un aspirante que reconoce las cifras
del temario puede descartar "1,56 metros" solo porque no le suena, sin
saber a qué caso corresponde cada estatura. Aun así es un defecto mucho
menor que el anterior: ninguna opción se descarta por la unidad, y para
hacerlo hay que haber estudiado el documento.

La validación solo cubre la unidad: no sabe si "11 min 30 s" es un tiempo
plausible para 2.400 m. Eso sigue dependiendo de la instrucción y de la
revisión del instructor.

## Instalación y uso

Requiere Python 3.10 o superior.

```bash
pip install -r requirements.txt
python crear_pdf_ejemplo.py        # crea datos/temario_ejemplo.pdf
```

```bash
export ANTHROPIC_API_KEY="tu_clave"
python asistente_temario.py consulta datos/temario_ejemplo.pdf "¿cuál es la estatura mínima?"
python asistente_temario.py simulacro datos/temario_ejemplo.pdf --preguntas 20
python saldo.py
```

En Windows (PowerShell): `$env:ANTHROPIC_API_KEY="tu_clave"`.

Ajusta `SALDO_INICIAL` al principio de `saldo.py` con el saldo que cargaste.

## Siguiente paso: RAG

Hoy, en modo consulta, el programa elige qué fragmentos mandar contando
palabras en común con la pregunta. Funciona con un temario corto, pero
falla con sinónimos: "¿cuánto debo medir?" no comparte ninguna palabra con
"estatura mínima".

Lo natural sería **indexar los fragmentos con embeddings**: convertir cada
fragmento (por ejemplo, cada artículo del reglamento) en un vector que
representa su significado, guardarlos una sola vez, y en cada consulta
recuperar solo los más parecidos a la pregunta. Eso es RAG (*retrieval
augmented generation*). Las ventajas:

- encuentra el artículo correcto aunque la pregunta use otras palabras;
- cada consulta manda unos pocos párrafos en vez del documento completo,
  así que cuesta menos y responde más rápido;
- escala a reglamentos de cientos de páginas o a varios documentos a la vez.

La verificación de citas no cambiaría: sigue siendo la garantía de que la
respuesta sale del documento.
