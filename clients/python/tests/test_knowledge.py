import unittest
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from cedrodb_client import KnowledgeBase
from cedrodb_client.knowledge import paragraphs, read_document


class KnowledgeTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.docs = self.root / "docs"
        self.docs.mkdir()
        (self.docs / "one.md").write_text("Refund within 30 days")
        (self.docs / "two.csv").write_text("product,price\nTea,10")
        self.db = KnowledgeBase(self.root / "db", dimensions=2, model="fixture",
                                embed=lambda texts: [[1, 0] for _ in texts])
        self.addCleanup(self.db.close)

    def test_ingest_and_rerank(self):
        self.assertEqual(self.db.ingest(self.docs), {"docs/one.md": 1, "docs/two.csv": 1})
        result = self.db.inspect("Refund", rerank=lambda q, rows: [0, 1], limit=1)
        self.assertEqual(result["passages"][0]["original_rank"], 2)
        self.assertEqual(result["citations"][0]["source"], "docs/two.csv")
        self.assertIn("product: Tea", result["context"])
        self.assertEqual(result["passages"][1]["excluded"], "limit")
        self.assertEqual(self.db.inspect("Refund", max_chars=1)["citations"], [])

    def test_readers(self):
        self.assertEqual(paragraphs("one two\n\nthree", 10), ["one two", "three"])
        self.assertEqual(paragraphs("abc", 1), list("abc"))
        with self.assertRaises(ValueError):
            read_document(self.docs)

    @unittest.skipUnless(find_spec("langchain_core") and find_spec("llama_index"), "frameworks")
    def test_frameworks(self):
        from cedrodb_client.tools import langchain, llama_index
        self.db.ingest(self.docs)
        docs = langchain(self.db).invoke("Refund")
        nodes = llama_index(self.db).retrieve("Refund")
        self.assertEqual(docs[0].metadata["source"], "docs/one.md")
        self.assertEqual(nodes[0].node.metadata["source"], "docs/one.md")

    @unittest.skipUnless(find_spec("mcp"), "optional MCP")
    def test_mcp(self):
        import asyncio
        from cedrodb_client.tools import mcp_server
        self.db.ingest(self.docs)
        server = mcp_server(self.db)
        tools = asyncio.run(server.list_tools())
        self.assertEqual([tool.name for tool in tools], ["retrieve"])
        result = asyncio.run(server.call_tool("retrieve", {"question": "Refund"}))
        self.assertIn("docs/one.md", str(result))

    def test_live_export(self):
        from cedrodb import Database
        self.db.ingest(self.docs)
        self.db.delete_document("docs/two.csv")
        archive = self.root / "live.bak"
        self.db.export_live_corpus(archive)
        Database.restore_backup(archive, self.root / "copy")
        with KnowledgeBase(self.root / "copy", dimensions=2, model="fixture",
                           embed=lambda texts: [[1, 0] for _ in texts]) as copy:
            self.assertEqual(copy.inspect("Refund")["matched"], 1)
            self.assertTrue(copy.delete_document("docs/one.md"))
        self.assertEqual(self.db.inspect("Refund")["matched"], 1)

    @unittest.skipUnless(find_spec("hnswlib"), "optional ANN")
    def test_ann_invalidated(self):
        self.db.ingest(self.docs)
        self.assertEqual(self.db.build_ann(), 2)
        self.assertEqual(len(self.db.approximate("Refund")), 2)
        self.db.delete_document("docs/one.md")
        with self.assertRaises(RuntimeError):
            self.db.approximate("Refund")

    @unittest.skipUnless(find_spec("bs4"), "optional HTML reader")
    def test_html(self):
        page = self.docs / "example.html"
        page.write_text("<p>Hello</p><script>alert(1)</script>")
        self.assertEqual(read_document(page), "Hello")
        url = "https://example.org/policy"
        self.assertTrue(self.db.ingest_web(url, fetch_html=lambda _: page.read_bytes()))
        self.assertEqual(self.db.inspect("Hello")["citations"][0]["source"], url)

    @patch("cedrodb_client.knowledge._ollama")
    def test_default_embeddings(self, api):
        api.return_value = {"embeddings": [[1.0, 0.0]]}
        with KnowledgeBase(self.root / "local", dimensions=2) as db:
            db.ingest(self.docs / "one.md")
            self.assertEqual(db.inspect("Refund")["matched"], 1)
            api.assert_called_with("embed", model="nomic-embed-text",
                                   input=["Refund"], truncate=False)

    @unittest.skipUnless(find_spec("pypdf"), "optional PDF")
    def test_pdf_without_text(self):
        from pypdf import PdfWriter
        path = self.docs / "scan.pdf"
        writer = PdfWriter()
        writer.add_blank_page(width=100, height=100)
        with path.open("wb") as target:
            writer.write(target)
        with self.assertRaises(ValueError):
            self.db.ingest(path)

    @patch("cedrodb_client.knowledge._ollama")
    def test_generation(self, api):
        self.db.ingest(self.docs)
        api.return_value = {"response": "30 days [1]", "eval_count": 4}
        result = self.db.ask("Refund", model="demo")
        self.assertEqual(result["output_tokens"], 4)
        self.assertEqual(result["citations"][0]["source"], "docs/one.md")
        self.assertIsNone(self.db.ask("Refund", model="demo", max_chars=1)["answer"])
        api.assert_called_once()

    @unittest.skipUnless(find_spec("fastapi") and find_spec("httpx") and
                         find_spec("prometheus_client"), "optional server")
    def test_local_api(self):
        from fastapi.testclient import TestClient
        from cedrodb_client.tools import application
        self.db.ingest(self.docs)
        with TestClient(application(self.db), base_url="http://localhost") as api:
            self.assertIn("RAG Inspector", api.get("/").text)
            self.assertEqual(api.get("/", headers={"host": "example.org"}).status_code, 400)
            result = api.post("/search", json={"question": "Refund"}).json()
            self.assertEqual(result["citations"][0]["source"], "docs/one.md")
            self.assertIn("cedro_retrieval_seconds_count", api.get("/metrics").text)
            self.assertEqual(api.post("/search", json={"question": ""}).status_code, 422)
