import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from cedrodb import CedroError, Database
from cedrodb.rag import RagIndex


class RagIndexTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "rag.cedro"

    @staticmethod
    def index(db, corpus="support", model="demo-v1"):
        return RagIndex(db, corpus, model=model, dimensions=2)

    def test_retrieves_citations_and_isolates_corpora_and_model_versions(self):
        with Database(self.path) as db:
            index = self.index(db)
            self.assertTrue(index.replace_document("handbook", [
                ("Guía de devoluciones", [1, 0]),
                ("Instrucciones de entrega", [0, 1]),
            ], metadata={"locale": "es"}))
            self.assertTrue(self.index(db, "private").replace_document(
                "private", [("Devoluciones", [1, 0])],
            ))
            self.assertTrue(self.index(db, model="demo-v2").replace_document(
                "model-v2", [("Devoluciones", [1, 0])],
            ))

        with Database(self.path) as db:
            page = self.index(db).retrieve(
                text="devoluciones", vector=[1, 0], min_vector_score=0.5,
                filters=[{"field": "/metadata/locale", "op": "eq", "value": "es"}],
            )
            self.assertEqual(page["mode"], "hybrid")
            self.assertEqual(page["scanned"], 2)
            self.assertEqual(len(page["passages"]), 1)
            hit = page["passages"][0]
            self.assertEqual((hit["source"], hit["chunk"]), ("handbook", 0))
            self.assertEqual(hit["text"], "Guía de devoluciones")
            self.assertEqual(hit["metadata"], {"locale": "es"})
            self.assertNotIn("embedding", hit)
            self.assertEqual(hit["vector_score"], 1.0)
            self.assertGreater(hit["text_score"], 0)

    def test_replacement_purges_stale_chunks_and_rejects_invalid_batch(self):
        with Database(self.path) as db:
            index = self.index(db)
            self.assertTrue(index.replace_document(
                "handbook", [("original", [1, 0]), ("stale", [0, 1])],
            ))
            with self.assertRaises(ValueError):
                index.replace_document("handbook", [("new", [1, 0]), ("bad", [1])])
            self.assertEqual(index.retrieve(text="original")["matched"], 1)
            self.assertEqual(index.retrieve(text="new")["matched"], 0)
            self.assertTrue(index.replace_document("handbook", [("updated", [1, 0])]))

        with Database(self.path) as db:
            index = self.index(db)
            self.assertEqual(index.retrieve(text="original stale")["matched"], 0)
            self.assertEqual(index.retrieve(text="updated")["matched"], 1)
            self.assertTrue(index.delete_document("handbook"))
            self.assertTrue(index.delete_document("handbook"))

        with Database(self.path) as db:
            self.assertEqual(self.index(db).retrieve(vector=[1, 0])["scanned"], 0)

    def test_stale_replacement_leaves_the_winning_document_intact(self):
        with Database(self.path) as db:
            index = self.index(db)
            index.replace_document("handbook", [("original", [1, 0])])

            def stale_chunks():
                yield ("stale", [1, 0])
                self.assertTrue(self.index(db).replace_document(
                    "handbook", [("winner", [1, 0])],
                ))

            self.assertFalse(index.replace_document("handbook", stale_chunks()))
            self.assertEqual(index.retrieve(text="stale")["matched"], 0)
            self.assertEqual(index.retrieve(text="winner")["matched"], 1)

    def test_retrieval_retains_native_scan_budget(self):
        with Database(self.path) as db:
            index = self.index(db)
            index.replace_document("handbook", [("first", [1, 0]), ("second", [0, 1])])
            with self.assertRaises(CedroError):
                index.retrieve(vector=[1, 0], max_scanned=1)
            with self.assertRaises(ValueError):
                index.retrieve(vector=[0, 0])
