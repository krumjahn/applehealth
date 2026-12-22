"""Tests for the named local-server entries in the model picker."""
import io
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from healthai import chat, models  # noqa: E402


class LocalServerTests(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        patcher = mock.patch.dict(os.environ, {"HOME": self.home})
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("OPENAI_API_KEY", None)
        os.environ.pop("APPLEHEALTH_PREFS", None)

    def test_rapid_mlx_is_listed_as_local_server(self):
        entries = {e[1]: e for e in models.MODELS if e[0] == "Local Servers"}
        self.assertIn("__rapidmlx__", entries)
        self.assertIn("localhost:8000", entries["__rapidmlx__"][2])

    def test_rapid_mlx_defaults_to_port_8000(self):
        with mock.patch("sys.stdin", io.StringIO("\nqwen3.5-4b\n")), \
                mock.patch("sys.stdout", io.StringIO()):
            result = models._handle_sentinel("__rapidmlx__", None)
        self.assertEqual(result, ("openai/qwen3.5-4b", None))
        prefs = json.loads((Path(self.home) / ".applehealth" / "ai_prefs.json").read_text())
        self.assertEqual(prefs["openai_compat_base"], "http://localhost:8000/v1")

    def test_chat_sends_placeholder_key_to_keyless_local_server(self):
        prefs = Path(self.home) / ".applehealth" / "ai_prefs.json"
        prefs.parent.mkdir(parents=True)
        prefs.write_text(json.dumps({
            "default_model": "openai/qwen3.5-4b",
            "openai_compat_base": "http://localhost:8000/v1",
            "output_dir": self.home,
        }))
        message = types.SimpleNamespace(content="ok")
        response = types.SimpleNamespace(choices=[types.SimpleNamespace(message=message)], usage=None)
        fake_litellm = types.SimpleNamespace(completion=mock.Mock(return_value=response))
        with mock.patch.dict(sys.modules, {"litellm": fake_litellm}), \
                mock.patch("sys.stdout", io.StringIO()):
            chat.chat("hi")
        kwargs = fake_litellm.completion.call_args.kwargs
        self.assertEqual(kwargs["api_base"], "http://localhost:8000/v1")
        self.assertTrue(kwargs["api_key"])


if __name__ == "__main__":
    unittest.main()
