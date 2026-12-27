"""Configurable LLM provider abstraction with structured outputs and token accounting."""

import hashlib
import math
from dataclasses import dataclass, field
from typing import Any, TypeVar

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.errors import ExternalServiceError, MissingCredentialsError

T = TypeVar("T", bound=BaseModel)

# Approximate per-1K token pricing (USD) for transparent cost estimation
_MODEL_PRICING_PER_1K: dict[str, tuple[float, float]] = {
    "gemini-3.5-flash-lite": (0.0001, 0.0004),
    "gemini-3.5-flash": (0.0003, 0.0012),
    "gemini-2.5-flash": (0.00015, 0.0006),
    "gemini-2.5-pro": (0.00125, 0.005),
    "gpt-4o-mini": (0.00015, 0.0006),
    "gpt-4o": (0.0025, 0.01),
    "llama-3.3-70b-versatile": (0.00059, 0.00079),
}


@dataclass
class ProviderRuntimeConfig:
    """Resolved provider keys and per-stage model choices for a research session."""

    default_provider: str = "google_gemini"
    planning_model: str = "gemini-3.5-flash-lite"
    query_model: str = "gemini-3.5-flash-lite"
    extraction_model: str = "gemini-3.5-flash-lite"
    verification_model: str = "gemini-3.5-flash-lite"
    synthesis_model: str = "gemini-3.5-flash-lite"
    api_keys: dict[str, str] = field(default_factory=dict)
    openai_compatible_base_url: str = ""

    def model_for_stage(self, stage: str) -> str:
        mapping = {
            "planning": self.planning_model,
            "query_generation": self.query_model,
            "extraction": self.extraction_model,
            "verification": self.verification_model,
            "synthesis": self.synthesis_model,
        }
        return mapping.get(stage, self.planning_model)


@dataclass
class TokenUsageRecord:
    tokens_input: int = 0
    tokens_output: int = 0
    estimated_cost_usd: float = 0.0

    def add(self, model_name: str, inp: int, out: int) -> None:
        self.tokens_input += inp
        self.tokens_output += out
        in_rate, out_rate = _MODEL_PRICING_PER_1K.get(model_name, (0.0005, 0.0015))
        self.estimated_cost_usd += (inp / 1000.0) * in_rate + (out / 1000.0) * out_rate


def resolve_provider_from_env(runtime: ProviderRuntimeConfig | None = None) -> ProviderRuntimeConfig:
    """Merge user-supplied encrypted keys with environment fallback configuration."""
    settings = get_settings()
    cfg = runtime or ProviderRuntimeConfig(
        default_provider=settings.default_llm_provider,
        planning_model=settings.planning_model,
        query_model=settings.query_model,
        extraction_model=settings.extraction_model,
        verification_model=settings.verification_model,
        synthesis_model=settings.synthesis_model,
        openai_compatible_base_url=settings.openai_compatible_base_url,
    )
    keys = dict(cfg.api_keys)
    if not keys.get("google_gemini") and settings.google_api_key:
        keys["google_gemini"] = settings.google_api_key
    if not keys.get("openai") and settings.openai_api_key:
        keys["openai"] = settings.openai_api_key
    if not keys.get("groq") and settings.groq_api_key:
        keys["groq"] = settings.groq_api_key
    if not keys.get("tavily") and settings.tavily_api_key:
        keys["tavily"] = settings.tavily_api_key
    if not keys.get("openai_compatible") and settings.openai_compatible_api_key:
        keys["openai_compatible"] = settings.openai_compatible_api_key
    cfg.api_keys = keys
    return cfg


def infer_provider_for_model(model_name: str, default_provider: str) -> str:
    lower = model_name.lower()
    if lower.startswith("gemini"):
        return "google_gemini"
    if lower.startswith(("gpt-", "o1", "o3", "o4")):
        return "openai"
    if lower.startswith(("llama", "mixtral", "qwen", "deepseek")):
        return "groq"
    return default_provider


def create_chat_model(
    stage: str,
    runtime: ProviderRuntimeConfig,
    temperature: float = 0.1,
) -> tuple[BaseChatModel, str]:
    """Instantiate a LangChain BaseChatModel for the requested workflow stage."""
    cfg = resolve_provider_from_env(runtime)
    model_name = cfg.model_for_stage(stage)
    provider = infer_provider_for_model(model_name, cfg.default_provider)

    api_key = cfg.api_keys.get(provider, "")
    if not api_key:
        # Try any available configured provider if user hasn't set the inferred one
        for fallback_provider, fallback_model in [
            ("google_gemini", "gemini-3.5-flash-lite"),
            ("openai", "gpt-4o-mini"),
            ("groq", "llama-3.3-70b-versatile"),
        ]:
            if cfg.api_keys.get(fallback_provider):
                provider = fallback_provider
                api_key = cfg.api_keys[fallback_provider]
                model_name = fallback_model
                break

    if not api_key:
        raise MissingCredentialsError(
            "No LLM provider API key is configured. Add a Gemini, OpenAI, or Groq key in Settings or environment variables.",
            details={"stage": stage, "expected_provider": provider},
        )

    if provider == "google_gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI

        return (
            ChatGoogleGenerativeAI(
                model=model_name,
                google_api_key=api_key,
                temperature=temperature,
                max_retries=2,
            ),
            model_name,
        )

    if provider == "openai":
        from langchain_openai import ChatOpenAI

        return (
            ChatOpenAI(
                model=model_name,
                api_key=api_key,
                temperature=temperature,
                max_retries=2,
                timeout=45,
            ),
            model_name,
        )

    if provider == "groq":
        from langchain_groq import ChatGroq

        return (
            ChatGroq(
                model=model_name,
                groq_api_key=api_key,
                temperature=temperature,
                max_retries=2,
            ),
            model_name,
        )

    if provider == "openai_compatible":
        from langchain_openai import ChatOpenAI

        return (
            ChatOpenAI(
                model=model_name,
                api_key=api_key,
                base_url=cfg.openai_compatible_base_url or None,
                temperature=temperature,
                max_retries=2,
                timeout=45,
            ),
            model_name,
        )

    raise MissingCredentialsError(f"Unsupported LLM provider: {provider}")


def _extract_usage(message: Any) -> tuple[int, int]:
    if isinstance(message, AIMessage) and isinstance(message.usage_metadata, dict):
        return (
            int(message.usage_metadata.get("input_tokens", 0)),
            int(message.usage_metadata.get("output_tokens", 0)),
        )
    return 0, 0


async def invoke_structured(
    *,
    stage: str,
    schema: type[T],
    system_prompt: str,
    user_prompt: str,
    runtime: ProviderRuntimeConfig,
    tracker: TokenUsageRecord | None = None,
    llm_override: BaseChatModel | None = None,
    temperature: float = 0.1,
) -> T:
    """Invoke an LLM with Pydantic structured output and track token usage."""
    if llm_override is not None:
        model = llm_override
        model_name = getattr(llm_override, "model_name", "custom")
    else:
        model, model_name = create_chat_model(stage=stage, runtime=runtime, temperature=temperature)

    structured = model.with_structured_output(schema, include_raw=True)
    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=user_prompt),
    ]
    try:
        result = await structured.ainvoke(messages)
    except Exception as exc:
        raise ExternalServiceError(
            f"LLM call failed during {stage}: {exc}",
            details={"stage": stage, "model": model_name},
        ) from exc

    if isinstance(result, dict) and "parsed" in result:
        raw_msg = result.get("raw")
        inp, out = _extract_usage(raw_msg)
        if tracker is not None:
            tracker.add(model_name, inp, out)
        parsed = result["parsed"]
        if parsed is None:
            raise ExternalServiceError(
                f"LLM returned unparseable structured output during {stage}",
                details={"stage": stage, "parsing_error": str(result.get("parsing_error"))},
            )
        return parsed  # type: ignore[return-value]

    if isinstance(result, schema):
        return result

    raise ExternalServiceError(f"Unexpected structured output type during {stage}")


def compute_lexical_embedding(text: str, dims: int = 128) -> list[float]:
    """Deterministic character-trigram hashed embedding for fast local semantic similarity."""
    vec = [0.0] * dims
    normalized = " ".join(text.lower().split())
    if len(normalized) < 3:
        return vec
    for i in range(len(normalized) - 2):
        trigram = normalized[i : i + 3]
        digest = hashlib.blake2b(trigram.encode("utf-8"), digest_size=4).digest()
        bucket = int.from_bytes(digest, "little") % dims
        vec[bucket] += 1.0
    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [round(v / norm, 6) for v in vec]
    return vec


async def embed_texts(texts: list[str], runtime: ProviderRuntimeConfig) -> list[list[float]]:
    """Compute embeddings using OpenAI/Google when available, else normalized trigram vectors."""
    if not texts:
        return []
    cfg = resolve_provider_from_env(runtime)
    try:
        if cfg.api_keys.get("openai"):
            from langchain_openai import OpenAIEmbeddings

            embedder = OpenAIEmbeddings(
                model="text-embedding-3-small",
                api_key=cfg.api_keys["openai"],
            )
            return await embedder.aembed_documents(texts)
        if cfg.api_keys.get("google_gemini"):
            from langchain_google_genai import GoogleGenerativeAIEmbeddings

            embedder = GoogleGenerativeAIEmbeddings(
                model="models/text-embedding-004",
                google_api_key=cfg.api_keys["google_gemini"],
            )
            return await embedder.aembed_documents(texts)
    except Exception:
        # Gracefully fall back to deterministic local vectors if embedding endpoint rate-limits
        pass

    return [compute_lexical_embedding(t) for t in texts]
