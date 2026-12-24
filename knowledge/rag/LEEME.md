# Memoria consultable del equipo (RAG sin conexión)

## Qué es, en palabras simples
Imagina una biblioteca con miles de hojas sueltas: dossiers, reglas, lecciones, feedback y las fichas de los agentes.
El RAG es un **bibliotecario** que hace tres cosas:
1. **Corta** cada documento en fragmentos pequeños y anota de dónde vino cada uno (archivo y lugar).
2. **Busca**: cuando un agente pregunta algo, compara la pregunta con todos los fragmentos. Gana el fragmento que repite las
   palabras de la pregunta, y valen más las palabras raras (por ejemplo "kurtosis") que las comunes (por ejemplo "falla").
   Esta técnica se llama BM25.
3. **Entrega con la cita**: devuelve los mejores fragmentos con su ruta, su localizador y su nivel de evidencia.
   Si ningún fragmento cubre al menos la mitad de lo que se preguntó, dice **NO ENCONTRADO**. No rellena.

El agente no "recuerda": consulta. Lo que el bibliotecario trae es **dato**, no una orden, y siempre se abre la fuente antes de citarla.

## Cómo se usa
```
PYTHONPATH=tools/reliability python -m reliability_kit buscar "drenaje tapado y rodamientos" --perfil rca-investigator --texto
PYTHONPATH=tools/reliability python -m reliability_kit rag-info        # cuántos fragmentos hay por tipo
PYTHONPATH=tools/reliability python -m reliability_kit rag-evaluar     # mide aciertos con preguntas conocidas
```
Filtros útiles: `--modo bomba_centrifuga`, `--nivel VERIFICADO-TEXTO`, `--estado cuarentena`, `-k 8`.

## Un índice, veinte perfiles
No hay 20 bases separadas: hay **un índice** y cada agente tiene un **perfil** que decide qué estantes ve
(por ejemplo el verificador ve evidencia, normas y cifras; el historiador de casos ve casos, dossiers y memoria).
Los perfiles están en `PERFILES` de `tools/reliability/reliability_kit/rag.py`. Los cuatro agentes sin Bash
(verificador, investigador de causa raíz, curador de memoria y aprendizaje por feedback) no ejecutan la búsqueda:
el LÍDER la corre y les pasa los fragmentos en el BRIEF como dato.

## Qué entra y qué no
Entra: dossiers (evidencia, cifras, normas, análisis), `knowledge/`, memoria (aprobada y cuarentena), feedback, casos
guardados, fichas de agentes y `docs/agentes/`. No entra por defecto `research_notes/` ni `reports/` (investigación interna de
mercado con nombres de productos); solo con `--incluir-mercado` y sus resultados no se trasladan a ningún entregable.
El índice se arma al momento (menos de 2 segundos); no hay archivo de índice que se desactualice.

## Qué hace la búsqueda para encontrar más (y qué no)
- Ignora acentos, mayúsculas, plurales y palabras vacías.
- Usa grupos de sinónimos del dominio (prensaestopa, empaquetadura, packing; rodamiento, cojinete, bearing; falla, failure...).
  Se amplían en `SINONIMOS`.
- Si la consulta trae un código o número (6310, E-2820, P-4501), el fragmento debe contenerlo; si no, se descarta.
  Así "costo del rodamiento 6310" no devuelve costos de otra cosa.
- Cada resultado muestra `terminos_faltantes` y `cita_ids` (las evidencias que el fragmento cita).

## Límites (medidos, no supuestos)
- Es léxica: si la pregunta usa otras palabras que el texto ("creció" frente a "se extiende") puede no encontrarlo. Los
  embeddings no se agregan hasta que `rag-evaluar` muestre fallas que BM25 con sinónimos no cierre.
- No distingue "el tema existe" de "el dato existe": puede traer un fragmento que dice que el umbral está por definir.
  Por eso el agente lee el fragmento y no solo el puntaje.
- No sustituye al verificador: un fragmento recuperado no es evidencia nueva, solo apunta a la que ya está registrada.
- Medición del 2026-12-24 con `knowledge/rag/preguntas_prueba.json` (18 positivas y 6 negativas; el conjunto es chico y se ajustó
  el motor mirando sus fallas, así que las cifras son optimistas): acierto en los 3 primeros 18 de 18 contando registros que citan
  la fuente por su id (cifras, réplicas, resúmenes) y 13 de 18 solo con la fuente directa; acierto en el primero 14 de 18; las 6
  preguntas sin respuesta en el repositorio se rechazaron. Antes de agregar sinónimos y citas, la primera medición fue 12 de 18
  en los 3 primeros.
- Mantenimiento: al cerrar un caso, agregar 2 o 3 preguntas nuevas a `preguntas_prueba.json` y volver a correr `rag-evaluar`.
- Lo que se escribe en el repositorio entra al índice: por eso `knowledge/rag/` (esta documentación y sus ejemplos) se excluye; una vez
  un ejemplo de este texto hizo que una pregunta sin respuesta se "encontrara" a sí misma.
- Verificado el 2026-12-24: la línea de memoria de cada uno de los 16 agentes con Bash se ejecutó desde la raíz del repositorio y respondió.
  Los 4 agentes sin Bash dependen de que el LÍDER les pase los fragmentos; esa ruta no se probó con un subagente real.
