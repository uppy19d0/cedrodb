# RAG local con CedroDB y Python

Instala `cedrodb==0.9.1` y ejecuta el [ejemplo sin servicios externos](../bindings/python/examples/rag_retrieval.py).
Usa fragmentos en español y vectores sintéticos para probar el flujo. Para datos
reales, tu aplicación extrae el texto, divide los documentos y llama al modelo de
embeddings. Usa el mismo modelo y revisión para indexar y consultar.

## Base de datos y cliente: dos capas

**CedroDB es la base de datos.** El paquete opcional `cedrodb-client` es una capa
Python para simplificar la integración: divide texto, llama a tu función de
embeddings, indexa documentos y arma contexto con citas mediante `RagClient`.
Consulta [la guía del cliente](../clients/python/README.md) si prefieres empezar
con texto completo. El `RagIndex` mostrado abajo es la API de menor nivel para
quienes ya preparan sus fragmentos y vectores.

El cliente 0.1.0 es experimental y se distribuye por código fuente y wheel desde
la página del proyecto. No está publicado en PyPI ni incluido en Docker 0.9.1.

## Para qué sirve en una aplicación RAG

RAG (generación aumentada por recuperación) consiste en buscar evidencia y pasarla
como contexto a un modelo de lenguaje. CedroDB aporta la persistencia y la
recuperación local. Un asistente de documentación puede guardar fragmentos de un
manual, recuperar los relevantes y conservar la referencia que luego mostrará
junto a su respuesta.

| Paso | Quién lo realiza |
| --- | --- |
| Extraer PDF, HTML o archivos y dividir el texto | Tu aplicación |
| Crear embeddings de fragmentos y consultas con el mismo modelo | Tu modelo local o proveedor |
| Guardar texto, vectores, referencias y metadatos | CedroDB |
| Recuperar por texto BM25, coseno exacto o ambos mediante RRF | CedroDB |
| Elegir contexto, generar la respuesta y validar las citas | Tu aplicación y el LLM |

### Beneficios concretos

- **Actualizar una fuente de forma coherente.** `replace_document` sustituye sus
  fragmentos y elimina los sobrantes en un solo commit; las condiciones detectan
  una edición concurrente. No garantiza una instantánea entre llamadas separadas.
- **Volver a la evidencia.** Cada pasaje conserva fuente, posición y metadatos
  para construir citas comprobables. El generador sigue pudiendo equivocarse.
- **Combinar señales de recuperación.** BM25 usa palabras; coseno compara vectores
  aportados por la aplicación; RRF fusiona los rankings. Evalúa qué modalidad
  funciona mejor con tus preguntas, sin asumir que híbrida siempre gana.
- **Integrar el estado del agente.** El mismo motor ofrece checkpoints, outbox y
  trabajos persistentes. Tu aplicación decide cuándo guardar avances y cómo
  reintentar tareas, sin promesas de entrega externa exactamente una vez.
- **Operar sin un servicio de base de datos separado.** Python y Node.js llaman
  al motor embebido. El helper `RagIndex` es de Python; Node.js utiliza las APIs de
  colecciones. Usar proveedores remotos de embeddings o LLM deja de ser un flujo
  completamente local.

### Ejemplo mínimo de recuperación

Guarda lo siguiente como `rag_demo.py`. Los vectores son sintéticos: sirven para
probar el contrato de la API, no para evaluar la relevancia semántica.

```python
from cedrodb import Database
from cedrodb.rag import RagIndex

with Database("./support.cedro") as db:
    index = RagIndex(db, "support-es", model="demo-v1", dimensions=2)
    updated = index.replace_document("manual#devoluciones", [
        ("Puedes devolver tu pedido dentro de 30 días.", [1.0, 0.0]),
        ("Conserva el comprobante de compra.", [0.8, 0.2]),
    ], metadata={"locale": "es"})
    if not updated:
        raise RuntimeError("La fuente cambió: relee antes de reintentar")
    result = index.retrieve(text="devolver pedido", vector=[1.0, 0.0], limit=2)
    for passage in result["passages"]:
        print(passage["source"], passage["chunk"], passage["text"])
```

```sh
python -m pip install cedrodb==0.9.1
python rag_demo.py
```

También puedes usar la imagen Docker con Python, montando el directorio del
script y un volumen para la base. En macOS/Linux:

```sh
docker run --rm -v "$PWD:/app:ro" -v cedrodb-rag:/data --entrypoint python uppython19/cedrodb:0.9.1 /app/rag_demo.py
```

En PowerShell:

```powershell
docker run --rm -v "${PWD}:/app:ro" -v cedrodb-rag:/data --entrypoint python uppython19/cedrodb:0.9.1 /app/rag_demo.py
```

El directorio de trabajo de la imagen es `/data`; por eso `./support.cedro` queda
en el volumen. Este ejemplo imprime pasajes, no una respuesta de un LLM.

### Cuándo encaja

Asistentes de documentación local, prototipos de memoria de agentes y catálogos
acotados que pertenecen a un solo proceso. CedroDB sigue siendo experimental:
no está validado para producción. Todos los documentos e índices activos viven
en RAM; el límite predeterminado de estado codificado es 64 MiB. No incorpora
índices ANN, replicación, cifrado ni compactación. Para un corpus grande o acceso
desde múltiples procesos, evalúa una base o servicio de búsqueda que cubra esos
requisitos. Los filtros de corpus no sustituyen permisos de acceso.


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
