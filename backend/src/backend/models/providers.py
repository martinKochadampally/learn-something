"""Construct command-scoped JSON model callables and account for each invocation."""

from functools import cache
import json
from time import perf_counter

from httpx import HTTPError, TimeoutException
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_deepseek import ChatDeepSeek
from langchain_ollama import ChatOllama
from langchain_openai import ChatOpenAI
from ollama import ResponseError
from openai import APIError, APIResponseValidationError, APITimeoutError

from ..settings import ModelRole, Settings
from .validation import ModelInput


def _unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def _usage(message, metadata):
    standard = getattr(message, "usage_metadata", None)
    if standard:
        return standard
    raw = metadata.get("token_usage") or {}
    if not isinstance(raw, dict):
        raw = {}
    inputs = raw.get("prompt_tokens", metadata.get("prompt_eval_count"))
    outputs = raw.get("completion_tokens", metadata.get("eval_count"))
    total = raw.get("total_tokens")
    if total is None and type(inputs) is int and type(outputs) is int:
        total = inputs + outputs
    usage = {"input_tokens": inputs, "output_tokens": outputs, "total_tokens": total}
    prompt = raw.get("prompt_tokens_details") or {}
    completion = raw.get("completion_tokens_details") or {}
    cached = prompt.get("cached_tokens") if isinstance(prompt, dict) else None
    if cached is None:
        cached = raw.get("prompt_cache_hit_tokens")
    if cached is not None:
        usage["input_token_details"] = {"cache_read": cached}
    if isinstance(completion, dict) and completion.get("reasoning_tokens") is not None:
        usage["output_token_details"] = {"reasoning": completion["reasoning_tokens"]}
    return usage if any(value is not None for value in usage.values()) else None


def _json_adapter(chat, provider, model, run, **options):
    local = provider == "ollama"
    response_limit = 256_000 if local else 2_000_000

    def invoke_json(operation, instructions, payload):
        content = json.dumps(payload, ensure_ascii=False)
        if not local and len(content.encode()) > 128_000:
            raise ValueError("Wiki planning request exceeds the input budget")
        messages = [SystemMessage(content=instructions), HumanMessage(content=content)]
        start = perf_counter()

        def record(outcome, usage=None):
            return run.record_call(operation, provider, model, (perf_counter() - start) * 1000,
                                   outcome, usage)

        try:
            if local and isinstance(payload, ModelInput):
                message = chat.invoke(messages, **{**options, "format": payload.response_schema})
            else:
                message = chat.invoke(messages, **options)
        except (TimeoutError, TimeoutException, APITimeoutError) as exc:
            record("timeout")
            raise OSError(f"{provider} request timed out") from exc
        except (APIResponseValidationError, ValueError, LookupError, TypeError, AttributeError) as exc:
            record("invalid_response")
            raise ValueError(f"Malformed {provider} response") from exc
        except (APIError, HTTPError, OSError, ResponseError) as exc:
            record("transport_error")
            raise OSError(f"{provider} request failed") from exc

        metadata = getattr(message, "response_metadata", None) or {}
        call_id = record("ok", _usage(message, metadata))
        try:
            reason = metadata.get("done_reason" if local else "finish_reason")
            if reason != "stop" and not (local and reason is None and metadata.get("done") is True):
                raise ValueError(f"Incomplete {provider} response")
            body = getattr(message, "content", None)
            if not isinstance(body, str):
                raise ValueError(f"Expected {provider} response text")
            if len(body.encode()) > response_limit:
                raise ValueError(f"Oversized {provider} response")
            result = json.loads(body, object_pairs_hook=_unique_keys)
            if not isinstance(result, dict):
                raise ValueError(f"Expected a {provider} JSON object")
            return result
        except (ValueError, RecursionError) as exc:
            run.diagnostic(call_id, "invalid_json")
            if isinstance(exc, RecursionError):
                raise ValueError("JSON response nested too deeply") from exc
            raise

    return invoke_json


def _build_model(settings, role, run):
    provider, model = settings.model_for(role)
    role_url = settings.primary_url if role == "primary" else settings.secondary_url
    base_url = (role_url or "").strip().rstrip("/")
    match provider:
        case "ollama":
            chat = ChatOllama(model=model, base_url=base_url or settings.ollama_url.rstrip("/"),
                              format="json", temperature=0, client_kwargs={"timeout": 90})
            return _json_adapter(chat, provider, model, run, stream=False)
        case "deepseek":
            key = settings.deepseek_api_key
            constructor = ChatDeepSeek
            options = {"max_tokens": 8192, "extra_body": {"thinking": {"type": "disabled"}}}
        case "openai":
            key = settings.openai_api_key
            constructor = ChatOpenAI
            options = {"max_completion_tokens": 8192, "use_responses_api": False}

    role_key = settings.primary_api_key if role == "primary" else settings.secondary_api_key
    api_key = next((candidate.get_secret_value().strip() for candidate in (role_key, key)
                    if candidate and candidate.get_secret_value().strip()), None)
    if not api_key:
        raise RuntimeError(f"Set {role.upper()}_API_KEY or {provider.upper()}_API_KEY for the selected model.")
    if base_url:
        options["base_url"] = base_url
    chat = constructor(model=model, api_key=api_key, timeout=120,
                       max_retries=0, **options)
    return _json_adapter(chat, provider, model, run,
                         response_format={"type": "json_object"}, stream=False)


def command_model(settings: Settings, run):
    """Create each configured role's model on first use."""

    @cache
    def get_model(role):
        return _build_model(settings, role, run)

    def for_role(role: ModelRole):
        def invoke(operation, instructions, payload):
            return get_model(settings.configured_role(role))(operation, instructions, payload)
        return invoke

    return for_role
