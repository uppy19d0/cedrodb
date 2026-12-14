"""Offline fragment ingestion and retrieval with deterministic test vectors."""

from pathlib import Path
from tempfile import TemporaryDirectory

from cedrodb import Database
from cedrodb.rag import RagIndex


def main():
    with TemporaryDirectory(prefix="cedrodb-rag-") as directory:
        with Database(Path(directory) / "support.cedro") as db:
            index = RagIndex(db, "support-es", model="demo-v1", dimensions=2)
            if not index.replace_document("manual#devoluciones", [
                ("Puedes devolver tu pedido dentro de 30 días.", [1, 0]),
                ("Conserva el comprobante de compra.", [0.8, 0.2]),
            ]):
                raise RuntimeError("El documento cambió durante la indexación")
            result = index.retrieve(
                text="¿Cuándo puedo devolver mi pedido?", vector=[1, 0], limit=2,
            )
            for passage in result["passages"]:
                print(f"[{passage['source']} · {passage['chunk'] + 1}] {passage['text']}")


if __name__ == "__main__":
    main()
