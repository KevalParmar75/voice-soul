"""Opt-in test for a disposable, empty PostgreSQL database with pgvector."""

import asyncio
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import auth
import cloning
import database
import import_data
import meter
import semantic
import store


class StorageTest(unittest.TestCase):
    def test_render_requires_database(self):
        with patch.dict(os.environ, {"RENDER": "true", "DATABASE_URL": ""}):
            with self.assertRaises(RuntimeError):
                database.start()

    @unittest.skipUnless(
        os.getenv("TEST_POSTGRES_URL"), "needs disposable TEST_POSTGRES_URL"
    )
    def test_migration_and_search(self):
        url = os.environ["TEST_POSTGRES_URL"]
        self.assertNotEqual(url, os.getenv("DATABASE_URL"))
        database.start(url)
        self.addCleanup(database.stop)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        data = Path(folder.name)
        (data / "sites").mkdir()
        user = dict(
            id="owner",
            email="test@example.org",
            password_hash=auth.hash_password("password"),
        )
        (data / "users.json").write_text(json.dumps({"owner": user}))
        (data / "sessions.json").write_text("{}")
        site = dict(
            id="first",
            owner_id="owner",
            pages=[dict(title="Returns", text="Thirty days")],
        )
        (data / "sites" / "first.json").write_text(json.dumps(site))
        self.assertEqual(import_data.migrate(data)["assistants"], 1)
        with self.assertRaises(ValueError):
            import_data.migrate(data)
        self.assertEqual(auth.authenticate_user("test@example.org", "password"), user)
        token = auth.create_session("owner")
        meter.usage("owner", turns=1)
        cloning.save_registry("owner", {"sample": {"name": "Local"}})
        database.stop()
        database.start(url)
        self.assertEqual(auth.get_user_by_token(token), user)
        self.assertEqual(meter.usage("owner")["turns"], 1)
        self.assertIn("sample", cloning.registry("owner"))
        auth.revoke_session(token)
        self.assertIsNone(auth.get_user_by_token(token))
        other = auth.register_user("other@example.org", "password", "Other")
        with self.assertRaises(ValueError):
            auth.register_user("other@example.org", "password", "Other")
        store.save_site(
            dict(
                id="second",
                owner_id=other["id"],
                pages=[dict(title="Secret", text="Private")],
            )
        )
        self.assertEqual(store.delete_site_for_owner("first", other["id"]), "forbidden")
        self.assertEqual(len(store.list_sites_for_owner("owner")), 1)

        async def fake(inputs, *_):
            return [[1.0, 0.0] for _ in inputs]

        async def search():
            self.assertTrue(await semantic.index_batch(semantic.config()))
            result = store.retrieve_with_scores(site, "unrelated")
            self.assertFalse(result["items"])
            await semantic.augment(site, "unrelated", result)
            self.assertEqual([r["title"] for r in result["items"]], ["Returns"])
            store.save_site(dict(site, name="Renamed"))
            self.assertFalse(await semantic.index_batch(semantic.config()))
            store.save_site(dict(site, pages=[]))
            result = store.retrieve_with_scores(site, "unrelated")
            await semantic.augment(site, "unrelated", result)
            self.assertFalse(result["items"])
            self.assertEqual(
                store.delete_site_for_owner("second", other["id"]), "deleted"
            )
            with database.pool.connection() as db:
                self.assertEqual(
                    db.execute("SELECT count(*) FROM vs_chunks").fetchone()[0], 0
                )

        with (
            patch.dict(
                os.environ,
                EMBEDDING_URL="https://test.invalid/embeddings",
                EMBEDDING_MODEL="fixture",
            ),
            patch("semantic.embed", fake),
        ):
            asyncio.run(search())
