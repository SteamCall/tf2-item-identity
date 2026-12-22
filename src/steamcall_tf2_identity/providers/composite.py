from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class CompositeSchemaProvider:
    providers: list[Any] = field(default_factory=list)

    def __getattr__(self, name: str) -> Callable[..., Any]:
        if not name.startswith("get_"):
            raise AttributeError(name)

        def _lookup(*args: Any, **kwargs: Any) -> Any:
            for provider in self.providers:
                fn = getattr(provider, name, None)
                if fn is None:
                    continue
                value = fn(*args, **kwargs)
                if value is not None:
                    return value
            return None

        return _lookup
