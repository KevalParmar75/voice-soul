import asyncio
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

import multilingual  # noqa: E402
import sarvam_client  # noqa: E402


class TestPhaseCDMultilingualAndPipeline(unittest.TestCase):
    def test_hindi_reply_repairs_marathi_and_removes_evidence_tag(self):
        response = Mock(is_error=False)
        marathi = "ईमेल पत्ता दिलेला नाही. तुम्ही संपर्क करू शकता."
        hindi = "ईमेल पता नहीं दिया गया है। आप संपर्क कर सकते हैं।"
        response.json.return_value = {"choices": [{"message": {"content": marathi + "</website_evidence>"}}]}
        with (
            patch.object(sarvam_client, "get_api_key", return_value="test"),
            patch.object(sarvam_client, "_post_with_retry", return_value=response),
            patch.object(sarvam_client, "translate_text", return_value=hindi) as translate,
        ):
            result = asyncio.run(sarvam_client.generate_answer("Portfolio", "keval no email?", "hi-IN", []))
        translate.assert_awaited_once_with(marathi, target_language_code="hi-IN", source_language_code="mr-IN")
        self.assertEqual(result, hindi)
        self.assertIsNone(multilingual.wrong_reply_language(marathi, "mr-IN"))
        self.assertEqual(multilingual.wrong_reply_language(hindi, "mr-IN"), "hi-IN")
        self.assertIsNone(multilingual.wrong_reply_language("support@example.com", "hi-IN"))

    def test_stt_strips_browser_codec_parameters(self) -> None:
        response = Mock(is_error=False)
        response.json.return_value = {"transcript": "Hello", "language_code": "en-IN"}
        with patch.object(sarvam_client, "get_api_key", return_value="test"), patch.object(
            sarvam_client, "_post_with_retry", new_callable=AsyncMock, return_value=response
        ) as post:
            for mime, expected in [
                ("audio/webm;codecs=opus", "audio/webm"),
                ("audio/mp4; codecs=mp4a.40.2", "audio/mp4"),
                ("audio/wav", "audio/wav"),
            ]:
                with self.subTest(mime=mime):
                    filename = "voice." + expected.split("/")[1]
                    asyncio.run(sarvam_client.speech_to_text(b"recording", filename, mime))
                    self.assertEqual(post.await_args.kwargs["files"]["file"], (filename, b"recording", expected))

    def test_odia_voice_and_script(self) -> None:
        question = "PayFlow ରେ UPI ଶୁଳ୍କ କେତେ?"
        self.assertEqual(multilingual.detect_script_language(question, "en-IN"), ("od-IN", "script"))
        self.assertEqual(multilingual.resolve_speaker("od-IN", "ishita_en_customer"), "ipsita_or_customer")
        self.assertEqual(multilingual.resolve_speaker("hi-IN", "ipsita_or_customer"), "roopa_hi_conversational")
        self.assertIn("ମାଇକ୍", multilingual.localized_message("empty_audio", "od-IN", "PayFlow"))

    def test_script_language_detection_gujarati_hindi_marathi_tamil(self) -> None:
        lang, src = multilingual.detect_script_language("UPI ફી કેટલી છે?", requested_language="en-IN")
        self.assertEqual(lang, "gu-IN")
        self.assertEqual(src, "script")

        lang_hi, _ = multilingual.detect_script_language("UPI शुल्क कितना है?", requested_language="en-IN")
        self.assertEqual(lang_hi, "hi-IN")

        lang_mr, _ = multilingual.detect_script_language("या वेबसाइटबद्दल माहिती आहे का?", requested_language="en-IN")
        self.assertEqual(lang_mr, "mr-IN")

        lang_ta, _ = multilingual.detect_script_language("உடனடி செட்டில்மென்ட் கட்டணம் எவ்வளவு?", requested_language="en-IN")
        self.assertEqual(lang_ta, "ta-IN")

    def test_language_continuity_from_history(self) -> None:
        raw = json.dumps([
            {"role": "user", "content": "UPI ફી કેટલી છે?", "language_code": "gu-IN"},
            {"role": "assistant", "content": "0% છે.", "language_code": "gu-IN"},
        ])
        history = multilingual.sanitize_conversation_history(raw)
        self.assertEqual(len(history), 2)
        prev_lang = multilingual.last_language_from_history(history)
        self.assertEqual(prev_lang, "gu-IN")

        lang, src = multilingual.detect_script_language("and what about cards?", requested_language="unknown", previous_language=prev_lang)
        self.assertEqual(lang, "gu-IN")
        self.assertEqual(src, "continuity")

    def test_resolve_speaker_respects_detected_language_over_mismatched_default(self) -> None:
        # Site default is English speaker, but visitor spoke Gujarati -> must switch to Gujarati speaker!
        self.assertEqual(multilingual.resolve_speaker("gu-IN", "ishita_en_customer"), "pooja_gu_customer")
        self.assertEqual(multilingual.resolve_speaker("hi-IN", "ishita_en_customer"), "roopa_hi_conversational")
        self.assertEqual(multilingual.resolve_speaker("ta-IN", "ishita_en_customer"), "nila_ta_customer")
        # When configured speaker matches detected language, keep it!
        self.assertEqual(multilingual.resolve_speaker("en-IN", "ishita_en_customer"), "ishita_en_customer")
        # Code-mix enhi speaker is valid for both Hindi and English
        self.assertEqual(multilingual.resolve_speaker("hi-IN", "ishita_enhi_customer"), "ishita_enhi_customer")

    def test_localized_abstention_messages(self) -> None:
        gu = multilingual.localized_message("no_evidence", "gu-IN", "PayFlow", {"email": "help@payflow.in"})
        self.assertIn("help@payflow.in", gu)
        self.assertIn("PayFlow", gu)

        hi = multilingual.localized_message("injection", "hi-IN", "PayFlow")
        self.assertIn("PayFlow", hi)

    def test_safe_tts_graceful_fallback(self) -> None:
        async def run():
            with patch.object(sarvam_client, "text_to_speech", new=AsyncMock(side_effect=RuntimeError("TTS outage"))):
                audio, err = await sarvam_client.safe_text_to_speech("Hello", "en-IN", "ishita_en_customer")
                self.assertIsNone(audio)
                self.assertIn("TTS outage", err)

        asyncio.run(run())


if __name__ == "__main__":
    unittest.main()
