import inspect
import os
import unittest
from unittest.mock import patch

from healthai import chat, cli
from healthai.models import _FEATURED


RETIRED_MODEL_IDS = {
    "gpt-4",
    "gpt-4-turbo",
    "gpt-3.5-turbo",
    "gpt-4o",
    "gpt-4o-mini",
    "gpt-4.1",
    "gpt-4.1-mini",
    "o4-mini",
    "codex-mini-latest",
    "gpt-5-codex-mini",
    "claude-3-5-sonnet-latest",
    "claude-3-5-haiku-latest",
    "claude-3-opus-latest",
    "claude-sonnet-4-5-20250929",
    "claude-sonnet-4-20250514",
    "grok-beta",
}


def _basename(model_id: str) -> str:
    return model_id.rsplit("/", 1)[-1]


class ModelDefaultTests(unittest.TestCase):
    def test_openai_and_claude_analysis_defaults_are_live_ids(self):
        openai_provider = next(p for p in cli.LITELLM_PROVIDERS if p["id"] == "openai")
        anthropic_provider = next(p for p in cli.LITELLM_PROVIDERS if p["id"] == "anthropic")
        xai_provider = next(p for p in cli.LITELLM_PROVIDERS if p["id"] == "xai")

        self.assertEqual(openai_provider["default_model"], "openai/gpt-6-luna")
        self.assertEqual(anthropic_provider["default_model"], "anthropic/claude-sonnet-5-6")
        self.assertEqual(xai_provider["default_model"], "xai/grok-4.3")

        self.assertIn(
            '_prompt_model_name("openai_model", "gpt-6-luna"',
            inspect.getsource(cli.analyze_with_chatgpt),
        )
        self.assertIn(
            '_prompt_model_name("claude_model", "claude-sonnet-5-6"',
            inspect.getsource(cli.analyze_with_claude),
        )
        grok_source = inspect.getsource(cli.analyze_with_grok)
        self.assertIn('_prompt_model_name("grok_model", "grok-4.3"', grok_source)
        self.assertIn("max_tokens=8000", grok_source)
        self.assertNotIn("grok-beta", grok_source)
        self.assertNotIn("max_tokens=2000", grok_source)

    def test_chat_defaults_use_live_ids(self):
        with patch.object(chat, "_load_prefs", return_value={}):
            self.assertEqual(chat.get_configured_model(), "gpt-6-luna")
        self.assertEqual(chat._LEGACY_PROVIDER_MAP["openai"], "gpt-6-luna")
        self.assertEqual(chat._LEGACY_PROVIDER_MAP["claude"], "claude-sonnet-5-6")
        self.assertEqual(chat._LEGACY_PROVIDER_MAP["grok"], "xai/grok-4.3")

    def test_featured_models_exclude_retired_ids(self):
        featured_ids = {_basename(entry[1]) for entry in _FEATURED}
        self.assertTrue({"gpt-6-luna", "gpt-5.6-terra", "gpt-5.5"} <= featured_ids)
        self.assertTrue(
            {"claude-sonnet-5-6", "claude-opus-5-6", "claude-haiku-5-5"} <= featured_ids
        )
        self.assertFalse(featured_ids & RETIRED_MODEL_IDS)

    def test_static_openai_and_anthropic_catalog_excludes_retired_ids(self):
        catalog_ids = {
            _basename(entry["model"])
            for entry in cli.LITELLM_MODEL_CATALOG
            if entry["provider_id"] in {"openai", "anthropic", "xai"}
        }
        self.assertIn("gpt-6-luna", catalog_ids)
        self.assertIn("claude-sonnet-5-6", catalog_ids)
        self.assertIn("grok-4.3", catalog_ids)
        self.assertFalse(catalog_ids & RETIRED_MODEL_IDS)

    def test_openai_request_kwargs_for_gpt_6_luna(self):
        messages = [{"role": "user", "content": "hi"}]
        kwargs = cli._openai_chat_kwargs("gpt-6-luna", messages, stream=True)

        self.assertEqual(kwargs["model"], "gpt-6-luna")
        self.assertEqual(kwargs["messages"], messages)
        self.assertTrue(kwargs["stream"])
        self.assertEqual(kwargs["max_completion_tokens"], 2000)
        self.assertNotIn("max_tokens", kwargs)
        self.assertNotIn("temperature", kwargs)

        prefixed = cli._openai_chat_kwargs("openai/gpt-6-luna", messages)
        self.assertEqual(prefixed["max_completion_tokens"], 2000)
        self.assertNotIn("temperature", prefixed)

    def test_openai_request_kwargs_keep_legacy_params_for_custom_models(self):
        messages = [{"role": "user", "content": "hi"}]
        kwargs = cli._openai_chat_kwargs("llama3", messages, stream=True)

        self.assertEqual(kwargs["max_tokens"], 2000)
        self.assertEqual(kwargs["temperature"], 0.3)
        self.assertNotIn("max_completion_tokens", kwargs)

        gpt4o = cli._openai_chat_kwargs("gpt-4o", messages)
        self.assertEqual(gpt4o["max_tokens"], 2000)
        self.assertEqual(gpt4o["temperature"], 0.3)

    def test_models_module_keeps_local_litellm_catalogue(self):
        self.assertEqual(os.environ.get("LITELLM_LOCAL_MODEL_COST_MAP"), "True")


if __name__ == "__main__":
    unittest.main()
