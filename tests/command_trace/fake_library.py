"""Recording stand-ins for the vendor libraries some drivers use instead of a port.

`FakeLibrary` replaces a Python module (or a .NET namespace) by an object that records every call and every
attribute assignment as a trace event, e.g. `PyVirtualBench('VB8012').acquire_function_generator(reset=False)`.
What a call returns is decided by `returns`, keyed by the name of the attribute that is called or read; anything
not listed returns another recording object, whose name is the call, so that chained calls stay readable.
"""

from __future__ import annotations

import enum
import hashlib
import types
from collections.abc import Callable
from typing import Any

import numpy as np

Recorder = Callable[[str, str], None]
ARRAY_HEAD = 4  # array elements shown in a trace; the digest covers all of them
LIST_HEAD = 8  # list or tuple items shown in a trace; the digest covers all of them


def describe(value: Any) -> str:  # noqa: ANN401, PLR0911 - any argument a driver passes
    """Return a short, stable text for an argument or a return value."""
    if isinstance(value, Fake):
        return object.__getattribute__(value, "_path")
    if isinstance(value, enum.Enum) and isinstance(value, int):
        return str(int(value))  # an IntEnum member is its number for the library: MsoCoupling.DC is 1
    if isinstance(value, float):
        return f"{value:.10g}"
    if isinstance(value, np.ndarray):
        items = [describe(v) for v in value.ravel().tolist()]
        return f"array(shape={value.shape}, [{shorten(items, ARRAY_HEAD)}])"
    if isinstance(value, (list, tuple)):
        inner = shorten([describe(v) for v in value], LIST_HEAD)
        return f"[{inner}]" if isinstance(value, list) else f"({inner})"
    if isinstance(value, type):
        return value.__name__
    return repr(value)


def shorten(items: list[str], head: int) -> str:
    """Join items; a longer sequence shows its first items and a digest of all, so any changed item shows."""
    if len(items) <= head:
        return ", ".join(items)
    digest = hashlib.sha256("\x1f".join(items).encode()).hexdigest()[:12]
    return f"{', '.join(items[:head])}, ... {len(items)} items, sha256 {digest}"


def describe_call(path: str, args: tuple, kwargs: dict) -> str:
    """Return `path(arg, key=value)`."""
    parts = [describe(a) for a in args] + [f"{k}={describe(v)}" for k, v in kwargs.items()]
    return f"{path}({', '.join(parts)})"


class Fake:
    """A recording object: attribute reads give child fakes, calls and assignments become trace events."""

    def __init__(self, path: str, library: FakeLibrary) -> None:
        object.__setattr__(self, "_path", path)
        object.__setattr__(self, "_library", library)
        object.__setattr__(self, "_attributes", {})

    def __getattr__(self, name: str) -> Any:  # noqa: ANN401
        if name.startswith("__") and name.endswith("__"):
            raise AttributeError(name)
        attributes = object.__getattribute__(self, "_attributes")
        if name in attributes:
            return attributes[name]
        library = object.__getattribute__(self, "_library")
        path = object.__getattribute__(self, "_path")
        return library.attribute(f"{path}.{name}" if path else name, name)

    def __setattr__(self, name: str, value: Any) -> None:  # noqa: ANN401
        object.__getattribute__(self, "_attributes")[name] = value
        library = object.__getattribute__(self, "_library")
        library.record("S", f"{object.__getattribute__(self, '_path')}.{name} = {describe(value)}")

    def __call__(self, *args: Any, **kwargs: Any) -> Any:  # noqa: ANN401
        """Record a call and return what the library's rules say."""
        library = object.__getattribute__(self, "_library")
        path = object.__getattribute__(self, "_path")
        return library.call(path, args, kwargs)

    def __repr__(self) -> str:
        return object.__getattribute__(self, "_path")

    def __iter__(self):  # noqa: ANN204
        return iter(())

    def __len__(self) -> int:
        return 0

    def __bool__(self) -> bool:
        return True

    def __float__(self) -> float:
        return 0.0

    def __int__(self) -> int:
        return 0

    def __index__(self) -> int:
        return 0

    def __or__(self, other: object) -> Fake:
        return self

    def __eq__(self, other: object) -> bool:
        if isinstance(other, Fake):
            return object.__getattribute__(self, "_path") == object.__getattribute__(other, "_path")
        return False

    def __hash__(self) -> int:
        return hash(object.__getattribute__(self, "_path"))

    def __mro_entries__(self, bases: tuple) -> tuple:
        return (object,)


class FakeLibrary:
    """The fake of one library: a tree of recording objects that share one event list.

    Args:
        name: The module name, e.g. 'pyvirtualbench'.
        returns: What calling (or reading) an attribute returns, keyed by its last name or by its full path. A
            callable value is called with the call's arguments; to return a callable itself, wrap it in `Value`.
        objects: Real objects the library provides by name, e.g. exception classes used in `except`.
        reads: Attribute names whose reads are recorded as events too (properties such as `Status`).
        exports: The names `from library import *` imports.
        signatures: Parameter names of functions, keyed by their last name, so that a call is recorded the same with
            positional and with keyword arguments.
    """

    def __init__(
        self,
        name: str,
        returns: dict[str, Any] | None = None,
        objects: dict[str, Any] | None = None,
        reads: tuple[str, ...] = (),
        exports: tuple[str, ...] = (),
        signatures: dict[str, tuple[str, ...]] | None = None,
    ) -> None:
        self.name = name
        self.returns = returns or {}
        self.objects = objects or {}
        self.reads = reads
        self.exports = exports
        self.signatures = signatures or {}
        self.events: list[tuple[str, str]] = []
        self.recorder: Recorder | None = None
        self.root = Fake("", self)

    def record(self, kind: str, text: str) -> None:
        """Pass an event to the recorder."""
        if self.recorder is not None:
            self.recorder(kind, text)

    def lookup(self, path: str) -> tuple[bool, Any]:
        """Return whether `returns` has an entry for the path or its last name, and the entry."""
        if path in self.returns:
            return True, self.returns[path]
        last = path.rsplit(".", 1)[-1]
        if last in self.returns:
            return True, self.returns[last]
        return False, None

    def attribute(self, path: str, name: str) -> Any:  # noqa: ANN401
        """Return the attribute at path: a real class, a recorded property read, or a child fake."""
        if name in self.objects:
            return self.objects[name]
        if name.endswith(("Exception", "Error")) and name[:1].isupper():
            cls = type(name, (Exception,), {})
            self.objects[name] = cls
            return cls
        if name in self.reads:
            found, value = self.lookup(path)
            value = value(path) if found and callable(value) and not isinstance(value, Fake) else value
            value = value if found else Fake(path, self)
            self.record("G", f"{path} -> {describe(value)}")
            return value
        return Fake(path, self)

    def call(self, path: str, args: tuple, kwargs: dict) -> Any:  # noqa: ANN401
        """Record a call and return what `returns` says, or a fake named after the call."""
        names = self.signatures.get(path.rsplit(".", 1)[-1])
        if names and len(args) <= len(names):
            recorded = dict(zip(names, args, strict=False)) | kwargs
            self.record("C", describe_call(path, (), {k: recorded[k] for k in names if k in recorded}))
        else:
            self.record("C", describe_call(path, args, kwargs))
        found, value = self.lookup(path)
        if not found:
            return Fake(f"{path.rsplit('.', 1)[-1]}()", self)
        if isinstance(value, Value):
            return value.value
        if callable(value) and not isinstance(value, (Fake, type)):
            return value(*args, **kwargs)
        return value

    def module(self, name: str | None = None) -> types.ModuleType:
        """Return a module object whose attributes are the fake's, to put into sys.modules."""
        module = types.ModuleType(name or self.name)
        root = self.root

        def module_getattr(attr: str) -> Any:  # noqa: ANN401
            if attr.startswith("__"):
                raise AttributeError(attr)
            return getattr(root, attr)

        module.__getattr__ = module_getattr  # type: ignore[method-assign]
        module.__all__ = list(self.exports)
        return module


class Value:
    """Wraps a callable that a fake call returns as it is instead of calling it."""

    def __init__(self, value: Any) -> None:  # noqa: ANN401
        self.value = value
