"""Offline coverage of wire requests, response validation, and usage accounting."""

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import ANY, Mock, patch

import httpx
import httpx2
from langchain_core.messages import AIMessage
from pydantic import ValidationError

from backend import settings as settings_module
from backend.models.providers import command_model
from backend.models.validation import ModelInput
from backend.settings import Settings


class ProviderTest(TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, clear=True))
        self.run = Mock()
        self.run.record_call.return_value = "call-1"

    def test_dotenv_discovery_from_source_and_installed_package(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        backend = root / "backend"
        backend.mkdir()
        (backend / "pyproject.toml").touch()
        (backend / ".env").write_text("SECONDARY_MODEL=ollama\n")
        (root / ".env").write_text("PRIMARY_MODEL=openai\n")
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(backend)

        for package in ("src", ".venv/lib/python3.12/site-packages"):
            with self.subTest(package=package):
                module_file = backend / package / "backend/settings.py"
                with patch.object(settings_module, "__file__", str(module_file)):
                    env_file = settings_module._default_env_file()
                self.assertEqual(env_file, (root / ".env").resolve())
                with patch.dict(Settings.model_config, env_file=env_file):
                    self.assertIsNone(Settings().secondary_model)
                    self.assertEqual(Settings().model_for("primary"), ("openai", "gpt-5-mini"))
                    with patch.dict(os.environ, PRIMARY_MODEL="ollama:custom"):
                        self.assertEqual(Settings().model_for("primary"), ("ollama", "custom"))

    def hosted(self, name, **credentials):
        settings = Settings(_env_file=None, primary_model=f"{name}:{name}-test", **credentials)
        return command_model(settings, self.run)("primary")

    def local(self, url, model):
        settings = Settings(_env_file=None, secondary_model=f"ollama:{model}",
                            ollama_url=url)
        return command_model(settings, self.run)("secondary")

    def test_hosted_requests_and_usage(self):
        for name, host, limit in (
            ("deepseek", "api.deepseek.com", "max_tokens"),
            ("openai", "api.openai.com", "max_completion_tokens"),
        ):
            with self.subTest(name=name):
                invoke = self.hosted(name, deepseek_api_key="deepseek-key", openai_api_key="openai-key")
                response = {"id": "fake", "model": name + "-test", "created": 1,
                            "object": "chat.completion", "choices": [{"index": 0,
                            "finish_reason": "stop", "message": {"role": "assistant", "content": "{}"}}],
                            "usage": {"prompt_tokens": 8, "completion_tokens": 3, "total_tokens": 11}}
                with patch.object(httpx2.Client, "send", side_effect=lambda request, **kwargs:
                                  httpx2.Response(200, json=response, request=request)) as send:
                    for operation in ("compile", "split"):
                        self.assertEqual(invoke(operation, "Return JSON", {"id": 1}), {})
                        self.run.record_call.assert_called_with(operation, name, name + "-test", ANY,
                                                                "ok", ANY)
                        usage = self.run.record_call.call_args.args[-1]
                        self.assertEqual([usage[k] for k in ("input_tokens", "output_tokens", "total_tokens")],
                                         [8, 3, 11])
                    self.assertEqual(send.call_count, 2)
                    request = send.call_args.args[0]
                self.assertEqual(request.url.host, host)
                self.assertEqual(request.headers["authorization"], f"Bearer {name}-key")
                self.assertEqual(request.extensions["timeout"]["read"], 120)
                body = json.loads(request.content)
                self.assertEqual(body["messages"], [{"role": "system", "content": "Return JSON"},
                                                   {"role": "user", "content": '{"id": 1}'}])
                self.assertFalse(body["stream"])
                self.assertEqual(body["model"], name + "-test")
                self.assertEqual(body["response_format"], {"type": "json_object"})
                self.assertEqual(body[limit], 8192)
                self.assertEqual(body.get("thinking"), {"type": "disabled"} if name == "deepseek" else None)
                with patch.object(httpx2.Client, "send", side_effect=httpx2.ConnectError("offline")) as send:
                    with self.assertRaises(OSError):
                        invoke("compile", "Return JSON", {})
                    send.assert_called_once()
                    self.run.record_call.assert_called_with("compile", name, name + "-test", ANY,
                                                            "transport_error", None)

    def test_local_wire_request(self):
        invoke = self.local("http://test.local:1234/", "local-test")
        response = {"message": {"role": "assistant", "content": '{"found": true}'}, "done": True,
                    "done_reason": "stop", "prompt_eval_count": 3, "eval_count": 2}
        with patch.object(httpx.Client, "send", side_effect=lambda request, **kwargs:
                          httpx.Response(200, json=response, request=request)) as send:
            self.assertEqual(invoke("rank", "Return JSON", {}), {"found": True})
        request = send.call_args.args[0]
        self.assertEqual(str(request.url), "http://test.local:1234/api/chat")
        self.assertEqual(request.extensions["timeout"]["read"], 90)
        body = json.loads(request.content)
        self.assertEqual(body["model"], "local-test")
        self.assertEqual(body["format"], "json")
        self.assertEqual(body["options"]["temperature"], 0)
        self.assertFalse(body["stream"])
        self.run.record_call.assert_called_once_with("rank", "ollama", "local-test", ANY, "ok",
                                                     {"input_tokens": 3, "output_tokens": 2, "total_tokens": 5})

    def test_local_response_schema_stays_out_of_the_prompt_payload(self):
        invoke = self.local("http://test.local:1234/", "local-test")
        schema = {"type": "object", "properties": {"found": {"type": "boolean"}}}
        response = {"message": {"role": "assistant", "content": '{"found": true}'}, "done": True,
                    "done_reason": "stop"}
        with patch.object(httpx.Client, "send", side_effect=lambda request, **kwargs:
                          httpx.Response(200, json=response, request=request)) as send:
            self.assertEqual(invoke("teach_turn", "Return JSON", ModelInput({"id": 1}, response_schema=schema)),
                             {"found": True})
        body = json.loads(send.call_args.args[0].content)
        self.assertEqual(body["format"], schema)
        self.assertEqual(json.loads(body["messages"][-1]["content"]), {"id": 1})

    def test_validation_retains_usage(self):
        usage = {"input_tokens": 3, "output_tokens": 2, "total_tokens": 5,
                 "input_token_details": {"cache_read": 1}, "output_token_details": {"reasoning": 1}}
        with patch("backend.models.providers.ChatDeepSeek") as constructor:
            invoke = self.hosted("deepseek", deepseek_api_key="fake")
            with self.assertRaisesRegex(ValueError, "input budget"):
                invoke("compile", "Return JSON", "é" * 64_000)
            self.run.record_call.assert_not_called()
            for content, reason in [('{"a":{"x":1,"x":2}}', "stop"), ("{", "stop"), ("[]", "stop"),
                                    ("{}", "length"), ("{}", None), ("é" * 1_000_001, "stop")]:
                self.run.reset_mock()
                constructor.return_value.invoke.return_value = AIMessage(
                    content=content, response_metadata={"finish_reason": reason}, usage_metadata=usage)
                with self.assertRaises(ValueError):
                    invoke("compile", "Return JSON", {})
                self.run.record_call.assert_called_once_with("compile", "deepseek", "deepseek-test",
                                                             ANY, "ok", usage)
                self.run.diagnostic.assert_called_once_with("call-1", "invalid_json")

    def test_metadata_fallback_and_timeout(self):
        with patch("backend.models.providers.ChatOllama") as constructor:
            invoke = self.local("http://localhost", "test")
            for metadata, expected in (
                ({}, None),
                ({"prompt_eval_count": 0}, {"input_tokens": 0, "output_tokens": None, "total_tokens": None}),
                ({"token_usage": {"prompt_tokens": 8, "completion_tokens": 3, "prompt_cache_hit_tokens": 2,
                                  "completion_tokens_details": {"reasoning_tokens": 1}}},
                 {"input_tokens": 8, "output_tokens": 3, "total_tokens": 11,
                  "input_token_details": {"cache_read": 2}, "output_token_details": {"reasoning": 1}}),
            ):
                constructor.return_value.invoke.return_value = AIMessage(
                    content="{}", response_metadata={"done": True, **metadata})
                invoke("rank", "Return JSON", {})
                self.run.record_call.assert_called_with("rank", "ollama", "test", ANY, "ok", expected)
            constructor.return_value.invoke.side_effect = httpx.ReadTimeout("timeout")
            with self.assertRaises(OSError):
                invoke("rank", "Return JSON", {})
            self.run.record_call.assert_called_with("rank", "ollama", "test", ANY, "timeout", None)

    def test_configuration(self):
        settings = Settings(_env_file=None)
        with self.assertRaisesRegex(ValueError, "Set PRIMARY_MODEL"):
            settings.model_for("primary")
        for role, provider, expected in (
            ("primary", "openai", ("openai", "gpt-5-mini")),
            ("secondary", "ollama", ("ollama", "mistral:latest")),
        ):
            settings = Settings(_env_file=None, **{f"{role}_model": provider})
            self.assertEqual(settings.model_for("primary"), expected)
            self.assertEqual(settings.model_for("secondary"), expected)
        settings = Settings(_env_file=None, primary_model="ollama:custom:8b",
                            secondary_model="deepseek:custom-model")
        self.assertEqual(settings.model_for("primary"), ("ollama", "custom:8b"))
        self.assertEqual(settings.model_for("secondary"), ("deepseek", "custom-model"))
        self.assertEqual(settings.usage_log_path, Path.home() / ".local/state/llm-wiki/usage.jsonl")
        with patch.dict(os.environ, USAGE_LOG_PATH="/tmp/custom.jsonl"):
            self.assertEqual(Settings(_env_file=None).usage_log_path, Path("/tmp/custom.jsonl"))
        with self.assertRaises(ValidationError):
            Settings(_env_file=None, primary_model="unsupported:model")
        with self.assertRaisesRegex(RuntimeError, "OPENAI_API_KEY"):
            self.hosted("openai", deepseek_api_key="fake")("compile", "Return JSON", {})

    def test_credentials_follow_the_configured_role(self):
        for secondary in (None, "openai:test"):
            with self.subTest(secondary=secondary), patch("backend.models.providers.ChatOpenAI") as chat:
                settings = Settings(_env_file=None, primary_model="openai:test",
                                    secondary_model=secondary, primary_api_key="primary-test-key",
                                    secondary_api_key="secondary-test-key", openai_api_key="shared-test-key",
                                    primary_url="https://primary.test/v1/",
                                    secondary_url="https://secondary.test/v1")
                chat.return_value.invoke.return_value = AIMessage(
                    content="{}", response_metadata={"finish_reason": "stop"},
                )
                model = command_model(settings, self.run)
                model("primary")("compile", "Return JSON", {})
                model("secondary")("rank", "Return JSON", {})
                expected = [("primary-test-key", "https://primary.test/v1")]
                if secondary:
                    expected.append(("secondary-test-key", "https://secondary.test/v1"))
                self.assertEqual([(call.kwargs["api_key"], call.kwargs["base_url"])
                                  for call in chat.call_args_list], expected)
