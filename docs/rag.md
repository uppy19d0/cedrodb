# RAG local con CedroDB y Python

Instala `cedrodb==0.9.1` y ejecuta el [ejemplo sin servicios externos](../bindings/python/examples/rag_retrieval.py).
Usa fragmentos en español y vectores sintéticos para probar el flujo. Para datos
reales, tu aplicación extrae el texto, divide los documentos y llama al modelo de
embeddings. Usa el mismo modelo y revisión para indexar y consultar.

## Ciclo de un documento

1. Abre la base de datos y crea `RagIndex(db, corpus, model=..., dimensions=...)`.
   Cada combinación de corpus, modelo y dimensiones tiene sus propias colecciones.
   Conserva esos valores al reabrir. Autoriza el acceso en la aplicación antes de
   seleccionar un corpus.
2. Llama a `replace_document(source, chunks, metadata=...)` con una referencia
   estable y pares de texto y vector. Se escriben todos los fragmentos y se borran
   los sobrantes en un solo commit. Un documento admite hasta 1 000 fragmentos,
   sujeto al límite de tamaño de documento, transacción y estado. Si la operación
   devuelve `False`, hubo una edición concurrente. Relee o vuelve a obtener el
   documento antes de decidir si reintentas.
3. Llama a `retrieve(text=..., vector=...)` para búsqueda híbrida. También puedes
   consultar por texto o vector. Aplica filtros como
   `{"field": "/metadata/locale", "op": "eq", "value": "es"}`. Cada pasaje devuelve
   `source`, el ordinal `chunk` desde cero, texto, metadatos y puntuaciones.
   Construye el contexto con los pasajes que caben en tu presupuesto de tokens
   y conserva su referencia para las citas. Si no hay evidencia suficiente,
   deja que el flujo de respuesta se abstenga.
4. Usa `delete_document(source)` para retirar los fragmentos de la búsqueda.
   El historial previo permanece en el log y las copias de seguridad. Escoge un
   identificador de modelo nuevo para reindexar cuando cambie el modelo.

## Qué validar antes de aumentar el corpus

- **Calidad de recuperación.** Etiqueta preguntas, pasajes y fuentes reales,
  incluyendo reformulaciones en español, tildes y consultas sin respuesta. Compara
  BM25, coseno e híbrida con Recall@k y precisión de citas. Usa el resultado para
  decidir si necesitas normalización lingüística o reranking. El tokenizador
  actual no pliega tildes ni aplica raíces.
- **Capacidad y latencia.** Mide p95, memoria, reapertura y escrituras concurrentes
  con el tamaño y las dimensiones que usarás. Cada búsqueda recorre candidatos
  de forma exacta bajo el mutex. El presupuesto predeterminado es 10 000 candidatos
  y superarlo devuelve un error. El estado activo vive en RAM. Evalúa índices de
  texto o vectores si los datos muestran que el escaneo se convierte en el cuello
  de botella.
- **Operación.** Si necesitas importaciones grandes, define cómo guardar el avance,
  reintentar lotes y registrar documentos rechazados. Si necesitas retención o
  borrado físico, el motor todavía requiere compactación y una política de
  cursores y copias de seguridad.

Consulta [el contrato de búsqueda](agents.md#scope-budgets-and-consistency) para
los límites de filtros, puntuaciones y escaneo.
