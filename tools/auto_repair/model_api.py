"""The address of the model's API (API_BASE_URL of .env): OpenRouter, or a
server of one's own; and the prompt cache marks of its requests."""
from typing import Optional


def is_local_url(url: Optional[str]) -> bool:
    """A model server on this machine or the local network."""
    import ipaddress
    from urllib.parse import urlparse
    host = (urlparse(url or "").hostname or "").lower()
    if host in ("localhost",) or host.endswith(".local"):
        return True
    try:
        address = ipaddress.ip_address(host)
        return address.is_loopback or address.is_private
    except ValueError:
        return False


def api_base(url: Optional[str]) -> Optional[str]:
    """scheme://host[:port] of the model API, without path or credentials."""
    from urllib.parse import urlparse
    if not url:
        return None
    parts = urlparse(url)
    return f"{parts.scheme}://{parts.hostname}" + (f":{parts.port}" if parts.port else "")


def with_cache_breakpoints(messages: list) -> list:
    """Mark cache breakpoints (Anthropic allows four): the system prompt, the
    last user or tool message, and the last one before the latest reply. The
    next request then reads the conversation up to its previous end from the
    cache, and writes the new part."""
    out = [dict(m) for m in messages]
    last_reply = max((i for i, m in enumerate(out) if m.get("role") == "assistant"), default=-1)
    inputs = [i for i, m in enumerate(out) if m.get("role") in ("user", "tool")]
    before_reply = [i for i in inputs if i < last_reply]
    marks = {i for i, m in enumerate(out[:1]) if m.get("role") == "system"}
    marks |= set(inputs[-1:]) | set(before_reply[-1:])
    for i in marks:
        content = out[i].get("content")
        if isinstance(content, str) and content:
            out[i]["content"] = [{"type": "text", "text": content, "cache_control": {"type": "ephemeral"}}]
        elif isinstance(content, list) and content:
            parts = [dict(p) for p in content]
            parts[-1]["cache_control"] = {"type": "ephemeral"}
            out[i]["content"] = parts
    return out
