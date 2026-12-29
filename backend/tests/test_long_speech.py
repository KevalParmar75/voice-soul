import base64
import io
import unittest
import wave
from unittest.mock import patch

import httpx

import cloning
import sarvam_client


def clip(value):
    data = io.BytesIO()
    with wave.open(data, "wb") as audio:
        audio.setparams((1, 1, 16000, 0, "NONE", "not compressed"))
        audio.writeframes(bytes([value]) * 100)
    return base64.b64encode(data.getvalue()).decode()


class LongSpeechTest(unittest.IsolatedAsyncioTestCase):
    async def test_full_walkthrough(self):
        first = "Open Studio. " * 30
        last = "Choose a voice and test your assistant. " * 5
        responses = [httpx.Response(200, json={"audios": [clip(i)]}) for i in (1, 2)]
        with (
            patch.object(sarvam_client, "get_api_key", return_value="test"),
            patch.object(sarvam_client, "_post_with_retry", side_effect=responses) as post,
        ):
            audio = await sarvam_client.text_to_speech(first + last)
        parts = [call.kwargs["json"]["inputs"][0] for call in post.call_args_list]
        self.assertEqual(" ".join(parts), (first + last).strip())
        self.assertTrue(all(len(part) <= 450 and part.endswith(".") for part in parts))
        with wave.open(io.BytesIO(base64.b64decode(audio))) as result:
            self.assertEqual(result.getnframes(), 200)
            self.assertEqual(result.readframes(200), bytes([1])*100 + bytes([2])*100)

    async def test_custom_voice(self):
        text = "अपनी आवाज़ रिकॉर्ड करें। " * 50
        with (
            patch.object(cloning, "resolve", return_value={"provider": "test"}),
            patch.object(cloning, "request", return_value={"audio": clip(1)}) as post,
        ):
            await cloning.speak("owner", "custom-test", text, "hi-IN", 1)
        parts = [call.kwargs["files"]["text"][1] for call in post.call_args_list]
        self.assertEqual(" ".join(parts), text.strip())
        self.assertTrue(all(len(part) <= 1000 for part in parts))
