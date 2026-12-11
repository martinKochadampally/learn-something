import json
import os
from unittest import TestCase
from unittest.mock import patch

from pydantic import ValidationError

from backend.compiler import _ask
from backend.settings import Settings


class ProviderTest(TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, clear=True))
        self.config = {"model": "deepseek-test", "openai_model": "openai-test"}

    def test_selected_credentials_model_and_payload(self):
        for name, host, token_limit in (
            ("deepseek", "api.deepseek.com", "max_tokens"),
            ("openai", "api.openai.com", "max_completion_tokens"),
        ):
            with self.subTest(provider=name), patch("backend.compiler.urlopen") as send:
                settings = Settings(_env_file=None, llm_provider=name,
                                    deepseek_api_key="deepseek-key", openai_api_key="openai-key")
                provider = settings.ingestion_provider(self.config)
                response = {"choices": [{"finish_reason": "stop", "message": {"content": "{}"}}]}
                send.return_value.__enter__.return_value.read.return_value = json.dumps(response).encode()
                self.assertEqual(_ask(provider, "Output JSON", {}), {})
                request = send.call_args.args[0]
                self.assertEqual(request.host, host)
                self.assertEqual(request.get_header("Authorization"), f"Bearer {name}-key")
                payload = json.loads(request.data)
                self.assertEqual(payload["model"], f"{name}-test")
                self.assertEqual(payload[token_limit], 8192)

    def test_defaults_and_invalid_configuration(self):
        self.assertEqual(Settings(_env_file=None).llm_provider, "deepseek")
        with self.assertRaises(ValidationError):
            Settings(_env_file=None, llm_provider="unsupported")
        settings = Settings(_env_file=None, llm_provider="openai", deepseek_api_key="deepseek-key")
        with patch("backend.compiler.urlopen") as send, self.assertRaisesRegex(RuntimeError, "OPENAI_API_KEY"):
            _ask(settings.ingestion_provider(self.config), "Output JSON", {})
        send.assert_not_called()
