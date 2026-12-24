from __future__ import annotations

from typing import Any


class Bob:
    pass


def py_name(self: Any) -> list[str]:
    return [item for item in globals() if globals()[item] is self]


bob = "fred"
fred = Bob()
james = 1
barry = 1
print(py_name(bob))
print(py_name(fred))
print(py_name(james))
