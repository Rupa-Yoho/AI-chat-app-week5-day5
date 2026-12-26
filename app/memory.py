"""Sliding window over the conversation history."""


def count_tokens(text: str) -> int:
    # Rough estimate (about 4 characters per token); works with any provider.
    return max(1, len(text) // 4)


def sliding_window(history: list[dict], max_tokens: int, system_prompt: str) -> list[dict]:
    """System prompt + the newest messages that fit. The latest is always kept."""
    budget = max_tokens - count_tokens(system_prompt)
    kept: list[dict] = []
    for msg in reversed(history):
        cost = count_tokens(msg["content"]) + 4 # per-message overhead
        if kept and cost > budget:
            break
        kept.append(msg)
        budget -= cost
    kept.reverse()
    while len(kept) > 1 and kept[0]["role"] != "user": # don't start with an orphan reply
        kept.pop(0)
    return [{"role": "system", "content": system_prompt}, *kept]