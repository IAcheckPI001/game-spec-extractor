"""ID có tiền tố kiểu OpenAI (docs/ARCHITECTURE.md §4)."""

from ulid import ULID


def new_id(prefix: str) -> str:
    return f"{prefix}_{ULID()}"
