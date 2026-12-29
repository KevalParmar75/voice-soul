import json
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import main
import store


class HomeGuideTest(unittest.TestCase):
    def test_guides(self):
        site = store.DEFAULT_VOICE_SOUL_SITE
        routes = {s["url"].split("#")[0] for s in site["sections"]}
        self.assertEqual(routes, {"/", "/studio", "/builder", "/docs", "/demo",
                                  "/lab", "/login", "/preview/[siteId]"})
        for question, expected in [
            ("help me clone voice", "studio-clone"),
            ("guide me through steps", "studio-start"),
            ("my phrase expired", "studio-recording"),
            ("how do I add a source", "studio-content"),
            ("how do I install a widget", "studio-widget"),
        ]:
            with self.subTest(question=question):
                result = store.retrieve_with_scores(site, question)
                self.assertEqual(result["items"][0]["id"], expected)

    def test_follow_up(self):
        history = [{"role": "user", "content": "Help me clone my voice"},
                   {"role": "assistant", "content": "Open Studio and choose Clone my voice."}]
        with (
            patch("store.get_site", return_value=store.DEFAULT_VOICE_SOUL_SITE),
            patch("sarvam_client.prism_analyze", return_value={"in_scope": True}),
            patch("sarvam_client.generate_answer", return_value="Name your voice.") as answer,
            patch("sarvam_client.safe_text_to_speech", return_value=(None, None)),
            patch("semantic.augment"),
        ):
            response = TestClient(main.app).post("/api/voice-ask", data={
                "site_id": "voice-soul", "text_query": "What next?",
                "language_code": "en-IN", "conversation_history": json.dumps(history),
            })
        self.assertEqual(response.status_code, 200)
        self.assertTrue(answer.call_args.kwargs["product_help"])
        self.assertIn("studio-clone", [s["id"] for s in answer.call_args.kwargs["chunks"]])
