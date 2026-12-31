import json
import os
from typing import Any, Callable, Dict, List
from lists_bridge import add_list_item, read_lists, remove_list_item

from tavily import TavilyClient

from ev_bridge import build_midna_ev_prompt

TOOL_SCHEMAS: List[Dict[str, Any]] = [
    {
    "type": "function",
    "function": {
        "name": "get_lists",
        "description": "Read the user's local lists (Alerts, Manga & Anime, or General Lists).",
        "parameters": {
            "type": "object",
            "properties": {
                "section": {
                    "type": "string",
                    "description": "Optional section name: 'Alerts', 'Manga & Anime', or 'General Lists'. Leave blank for all.",
                }
            },
        },
    },
},
{
    "type": "function",
    "function": {
        "name": "add_list_item",
        "description": "Add an item to Alerts, Manga & Anime, or General Lists.",
        "parameters": {
            "type": "object",
            "properties": {
                "section": {
                    "type": "string",
                    "description": "Target section: 'Alerts', 'Manga & Anime', or 'General Lists'.",
                },
                "item": {
                    "type": "string",
                    "description": "The item text to add.",
                },
            },
            "required": ["section", "item"],
        },
    },
},
{
    "type": "function",
    "function": {
        "name": "remove_list_item",
        "description": "Remove an item from a list section by matching a keyword.",
        "parameters": {
            "type": "object",
            "properties": {
                "section": {"type": "string"},
                "keyword": {"type": "string"},
            },
            "required": ["section", "keyword"],
        },
    },
},
]
def _run_get_ev_picks(max_picks: int = 5, use_tavily: bool = True) -> Dict[str, Any]:
    prompt_text = build_midna_ev_prompt(max_picks=max_picks, use_tavily=use_tavily)
    return {"ev_report": prompt_text}


def _run_web_search(query: str, max_results: int = 3) -> Dict[str, Any]:
    """Run a basic Tavily search (1 credit/call) and return compact results."""
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        return {"error": "TAVILY_API_KEY is not set in .env"}

    client = TavilyClient(api_key=api_key)
    response = client.search(
        query=query,
        search_depth="basic",
        max_results=max_results,
    )
    results = [
        {
            "title": r.get("title", ""),
            "url": r.get("url", ""),
            "content": (r.get("content") or "")[:400],
        }
        for r in response.get("results", [])
    ]
    return {"query": query, "results": results}


TOOL_DISPATCH: Dict[str, Callable[..., Any]] = {
    "get_ev_picks": _run_get_ev_picks,
    "web_search": _run_web_search,
    "get_lists": read_lists,
    "add_list_item": add_list_item,
    "remove_list_item": remove_list_item,
}


def execute_tool_call(tool_call: Any) -> str:
    """Execute a LiteLLM tool call object and return JSON text for the model."""
    name = tool_call.function.name
    raw_args = tool_call.function.arguments or "{}"
    try:
        args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
    except json.JSONDecodeError:
        return json.dumps({"error": f"Invalid JSON arguments for {name}"})

    fn = TOOL_DISPATCH.get(name)
    if not fn:
        return json.dumps({"error": f"Unknown tool: {name}"})

    try:
        result = fn(**args)
        return json.dumps(result, default=str)
    except Exception as exc:
        return json.dumps({"error": str(exc)})