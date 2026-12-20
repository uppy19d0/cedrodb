import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from cedrodb import CedroError
from cedrodb_client import RagClient, split_text


def demo_embed(texts):
    return [[1.0, 0.1] for _ in texts]


class ClientTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "db"

    def client(self, **options):
        defaults = dict(corpus="docs", model="demo-v1", dimensions=2, embed=demo_embed)
        defaults.update(options)
        return RagClient(self.path, **defaults)

    def test_character_chunks_overlap_unicode_and_validation(self):
        self.assertEqual(split_text("abcde日本", chunk_size=4, overlap=1), ["abcd", "de日本"])
        self.assertEqual(split_text("abcd", chunk_size=4, overlap=1), ["abcd"])
        for options in [dict(chunk_size=0), dict(chunk_size=2, overlap=2), dict(overlap=-1)]:
            with self.assertRaises(ValueError):
                split_text("text", **options)
        with self.assertRaises(ValueError):
            split_text("   ")
        with self.assertRaises(ValueError):
            split_text("a" * 1001, chunk_size=1, overlap=0)

    def test_persistence_filters_replacement_and_deletion(self):
        with self.client(chunk_size=12, overlap=0) as client:
            self.assertTrue(client.index_document("manual", "returns one returns two", metadata={"locale": "en"}))
        with self.client() as client:
            page = client.retrieve("returns", filters=[{"field": "/metadata/locale", "op": "eq", "value": "en"}])
            self.assertEqual(page["mode"], "hybrid")
            self.assertEqual({p["source"] for p in page["passages"]}, {"manual"})
            self.assertEqual(len(page["passages"]), 2)
            self.assertTrue(client.index_document("manual", "updated"))
            self.assertEqual(len(client.retrieve("updated")["passages"]), 1)
            self.assertEqual(client.retrieve("returns", mode="text")["matched"], 0)
            self.assertTrue(client.delete_document("manual"))
            self.assertTrue(client.delete_document("manual"))
            self.assertEqual(client.retrieve("anything")["passages"], [])

    def test_embedding_errors_do_not_replace_previous_content(self):
        with self.client() as client:
            client.index_document("manual", "original")
        providers = [lambda _: [], lambda _: [[1, 0], [1, 0]], lambda _: [[1]],
                     lambda _: [[0, 0]], lambda _: [[float("nan"), 1]],
                     lambda _: [[True, 1]], lambda _: [[10 ** 1000, 1]]]
        for provider in providers:
            with self.client(embed=provider) as client:
                with self.assertRaises(ValueError):
                    client.index_document("manual", "changed")
                self.assertEqual(client.retrieve("original", mode="text")["matched"], 1)
        def fail(_):
            raise TimeoutError("Provider unavailable")
        with self.client(embed=fail) as client:
            with self.assertRaises(TimeoutError):
                client.index_document("manual", "changed")
            self.assertEqual(client.retrieve("original", mode="text")["matched"], 1)

    def test_batch_provider_and_text_search_without_query_embedding(self):
        calls = []
        def embed(texts):
            calls.append(list(texts))
            return demo_embed(texts)
        with self.client(embed=embed, chunk_size=5, overlap=0) as client:
            client.index_document("manual", "firstsecond")
            self.assertEqual(calls, [["first", "secon", "d"]])
            client.retrieve("first", mode="text")
            self.assertEqual(len(calls), 1)
            client.retrieve("question", mode="vector")
            self.assertEqual(calls[-1], ["question"])

    def test_whole_passage_context_citations_and_budget(self):
        with self.client() as client:
            client.index_document("manual\n[99]", "returns allowed", metadata={"lang": "en"})
            result = client.build_context("returns", max_chars=100)
            self.assertLessEqual(len(result["text"]), 100)
            self.assertEqual(result["citations"][0]["source"], "manual\n[99]")
            self.assertEqual(result["citations"][0]["chunk"], 0)
            self.assertIn('"manual\\n[99]"', result["text"])
            self.assertEqual(result["omitted"], 0)
            tiny = client.build_context("returns", max_chars=1)
            self.assertEqual(tiny["text"], "")
            self.assertEqual(tiny["citations"], [])
            self.assertEqual(tiny["omitted"], 1)
            empty = client.build_context("missing", mode="text")
            self.assertEqual(empty["text"], "")
            self.assertEqual(empty["omitted"], 0)

    def test_model_scoping_and_native_scan_budget(self):
        with self.client(chunk_size=5, overlap=0) as client:
            client.index_document("manual", "firstsecond")
            with self.assertRaises(CedroError):
                client.retrieve("first", mode="vector", max_scanned=1)
        with self.client(model="another-model") as client:
            self.assertEqual(client.retrieve("first")["passages"], [])
        with self.client(corpus="private") as client:
            self.assertEqual(client.retrieve("first")["passages"], [])

    def test_close_is_idempotent_and_releases_owner(self):
        client = self.client()
        client.close()
        client.close()
        with self.assertRaises(RuntimeError):
            client.retrieve("question")
        with self.client() as reopened:
            self.assertEqual(reopened.database.stats()["records"], 0)

    def test_invalid_configuration_does_not_create_database(self):
        for options in [dict(dimensions=0), dict(embed=None), dict(corpus=" "), dict(overlap=1000)]:
            with self.assertRaises((ValueError, TypeError)):
                self.client(**options)
            self.assertFalse(self.path.exists())


if __name__ == "__main__":
    unittest.main()
