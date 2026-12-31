import logging
import os
import re
import time

from dotenv import load_dotenv
import litellm
from litellm import Router
from tavily import TavilyClient

from tools import TOOL_SCHEMAS, execute_tool_call

load_dotenv()
litellm.drop_params = True

LOGGER = logging.getLogger(__name__)


# Strip Qwen3 <think>...</think> blocks before saving to history/logs
def strip_thinking(text: str) -> str:
    return re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()


def redact_secrets(text: str) -> str:
    """Strips common API key/token patterns before logging or sending to a model."""
    patterns = [
        r"sk-[a-zA-Z0-9_-]{20,}",        # OpenAI-style keys
        r"AIza[0-9A-Za-z_-]{35}",        # Gemini API keys
        r"tvly-[a-zA-Z0-9_-]{20,}",      # Tavily keys
    ]
    for pattern in patterns:
        text = re.sub(pattern, "[REDACTED]", text)
    return text


# Base Ollama presets for qwen3:4b
OLLAMA_BASE = os.getenv("OLLAMA_API_BASE", "http://localhost:11434")
QWEN_FAST_PARAMS = {
    "model": "ollama/qwen3:4b",
    "api_base": OLLAMA_BASE,
    "num_ctx": 8192,
    "temperature": 0.7,
    "top_p": 0.8,
    "top_k": 20,
}
QWEN_THINK_PARAMS = {
    "model": "ollama/qwen3:4b",
    "api_base": OLLAMA_BASE,
    "num_ctx": 8192,
    "temperature": 0.6,
    "top_p": 0.95,
    "top_k": 20,
}

model_list = [
    {"model_name": "local-backup", "litellm_params": QWEN_FAST_PARAMS},
    {"model_name": "local-think", "litellm_params": QWEN_THINK_PARAMS},
]

if os.getenv("GEMINI_API_KEY"):
    model_list.extend([
        {
            "model_name": "smart",
            "litellm_params": {
                "model": "gemini/gemini-3.8-flash",
                "api_key": os.getenv("GEMINI_API_KEY"),
            },
        },
        {
            "model_name": "tier-2-fast",
            "litellm_params": {
                "model": "gemini/gemini-3.5-flash-lite",
                "api_key": os.getenv("GEMINI_API_KEY"),
            },
        },
        {
            "model_name": "tier-3-backup",
            "litellm_params": {
                "model": "gemini/gemini-3.1-flash-lite",
                "api_key": os.getenv("GEMINI_API_KEY"),
            },
        },
    ])

if os.getenv("OPENAI_API_KEY"):
    model_list.append({
        "model_name": "smart",
        "litellm_params": {
            "model": "openai/gpt-4o-mini",
            "api_key": os.getenv("OPENAI_API_KEY"),
        },
    })

if os.getenv("DEEPINFRA_API_KEY"):
    model_list.append({
        "model_name": "deepseek",
        "litellm_params": {
            "model": os.getenv(
                "DEEPSEEK_MODEL", "deepinfra/deepseek-ai/DeepSeek-V4.1-Flash"
            ),
            "api_key": os.getenv("DEEPINFRA_API_KEY"),
        },
    })

if not any(item["model_name"] == "smart" for item in model_list):
    model_list.append({
        "model_name": "smart",
        "litellm_params": QWEN_FAST_PARAMS,
    })

router = Router(
    model_list=model_list,
    fallbacks=[
        {"smart": ["tier-2-fast", "tier-3-backup", "local-backup"]},
        {"tier-2-fast": ["tier-3-backup", "local-backup"]},
        {"tier-3-backup": ["local-backup"]},
    ],
    num_retries=0,
    timeout=15,
)

tavily_key = os.getenv("TAVILY_API_KEY")
tavily_client = TavilyClient(api_key=tavily_key) if tavily_key else None

LIVE_KEYWORDS = ("weather", "score", "won", "tonight", "today", "news", "price", "current")


def available_models() -> list[str]:
    """Return unique model aliases configured for this environment."""
    return list(dict.fromkeys(item["model_name"] for item in model_list))


def web_search(query: str, max_results: int = 4) -> str:
    if not tavily_client:
        return ""
    try:
        response = tavily_client.search(query=query, max_results=max_results)
        results = response.get("results")
        if not results:
            return ""
        lines = [
            f"- {result.get('title')}: {result.get('content')} ({result.get('url')})"
            for result in results
        ]
        return "\n\n[Live Web Search Results]\n" + "\n".join(lines)
    except Exception as exc:
        LOGGER.warning("Web search failed for %r: %s", query, exc)
        return ""


def _build_messages(
    prompt: str,
    model: str,
    system_prompt: str = "",
    history: list[dict] | None = None,
    auto_search: bool = True,
) -> list[dict]:
    """Build clean multi-turn messages with system prompt and optional keyword search."""
    messages = []
    if system_prompt.strip():
        messages.append({"role": "system", "content": system_prompt.strip()})

    if history:
        for msg in history:
            role = msg.get("role")
            content = msg.get("content", "")
            if role in ("user", "assistant") and content:
                clean = strip_thinking(content) if role == "assistant" else content
                messages.append({"role": role, "content": clean})

    # Search strictly on the user's raw prompt when auto_search is enabled
    search_context = (
        web_search(prompt)
        if auto_search and any(kw in prompt.lower() for kw in LIVE_KEYWORDS)
        else ""
    )
    final_prompt = f"{prompt}{search_context}" if search_context else prompt

    # Append /no_think for fast local turns
    if model == "local-backup" and "/no_think" not in final_prompt:
        final_prompt = f"{final_prompt}\n/no_think"

    messages.append({"role": "user", "content": final_prompt})
    return messages


def ask(
    prompt: str,
    model: str = "smart",
    system_prompt: str = "",
    history: list[dict] | None = None,
) -> str:
    """Send a prompt to the router with automatic tier fallback and web search."""
    messages = _build_messages(prompt, model, system_prompt, history)
    response = router.completion(model=model, messages=messages)
    content = response.choices[0].message.content  # type: ignore[union-attr]
    if not content:
        raise RuntimeError("The model returned an empty response.")
    return strip_thinking(content)


def ask_stream(
    prompt: str,
    model: str = "smart",
    system_prompt: str = "",
    history: list[dict] | None = None,
):
    """Yield streamed response text from the router."""
    messages = _build_messages(prompt, model, system_prompt, history)
    response = router.completion(model=model, messages=messages, stream=True)
    for chunk in response:
        delta = chunk.choices[0].delta.content  # type: ignore[union-attr]
        if delta:
            yield delta


def ask_with_tools(
    prompt: str,
    model: str = "smart",
    system_prompt: str = "",
    history: list[dict] | None = None,
    max_tool_rounds: int = 3,
) -> str:
    """Run a multi-step tool-calling turn using tools.py (EV picks + Tavily search)."""
    is_local = model.startswith("local")
    messages = _build_messages(
        prompt, model, system_prompt, history, auto_search=False
    )

    # Never expose live web_search when running strictly local
    active_tools = (
        [t for t in TOOL_SCHEMAS if t["function"]["name"] != "web_search"]
        if is_local
        else TOOL_SCHEMAS
    )

    for round_num in range(max_tool_rounds):
        t0 = time.perf_counter()
        response = router.completion(
            model=model,
            messages=messages,
            tools=active_tools,
        )
        elapsed = time.perf_counter() - t0
        actual_model = getattr(response, "model", model)
        print(f"[Midna] round {round_num + 1} | {actual_model} | {elapsed:.2f}s")
        msg = response.choices[0].message  # type: ignore[union-attr]
        tool_calls = getattr(msg, "tool_calls", None)

        if not tool_calls:
            content = msg.content or ""
            return strip_thinking(content)

        messages.append(
            {
                "role": "assistant",
                "content": msg.content or None,
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        },
                    }
                    for tc in tool_calls
                ],
            }
        )

        for tc in tool_calls:
            tool_output = execute_tool_call(tc)
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": tool_output,
                }
            )

    return "I hit my tool-call limit for this turn. Try narrowing the request."