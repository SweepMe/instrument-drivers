"""Normalize traces and list the differences between two of them, step by step.

What does not change the behaviour is normalized away: whitespace, the case and the long or short form of SCPI
mnemonics (VOLTage, :VOLT, volt), the notation of numbers (1, 1.0, 1E0), the text read back (it follows from what
was written) and messages to the user. Commands chained with ';' count as separate commands.
"""

from __future__ import annotations

import ast
import difflib
import re
from dataclasses import dataclass
from typing import Any

from responder import normalize_header, short_form
from transports import as_text

COMPARED_KINDS = {"P", "O", "W", "WB", "R", "RB", "C", "S", "G", "V", "E"}
NUMBER = re.compile(r"(?<![\w.])[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?(?![\w.])")
NUMBER_WITH_UNIT = re.compile(r"(?<![\w.])([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)([A-Za-z]{1,3})(?![\w.])")
WORD = re.compile(r"[A-Za-z]+\d*")
LEADING_DEFAULT_NODES = {"SOUR", "SENS"}
DEFAULT_NODES = {"LEV", "IMM", "AMPL", "STAT"}
BOOLEANS = {"ON": "1", "OFF": "0"}  # SCPI booleans: OUTP ON is OUTP 1
LINE_BREAKS = "\r\n"


def canonical_number(match: re.Match) -> str:
    """Write a number the same way however it was formatted."""
    return f"{float(match.group(0)):.10g}"


def canonical_number_with_unit(match: re.Match) -> str:
    """Write a number with a unit (1E-6S, 0.00000E+00V) the same way however the number was formatted."""
    return f"{float(match.group(1)):.10g}{match.group(2).upper()}"


def normalize_arguments(arguments: str) -> str:
    """Normalize the arguments of a SCPI command: numbers, case and short form of words, whitespace."""
    parts = re.split(r"(\"[^\"]*\"|'[^']*')", arguments)
    out = []
    for index, part in enumerate(parts):
        if index % 2:  # a quoted string stays as it is
            out.append(part)
            continue
        text = NUMBER.sub(canonical_number, NUMBER_WITH_UNIT.sub(canonical_number_with_unit, part))
        text = WORD.sub(lambda m: BOOLEANS.get(m.group(0).upper(), short_form(m.group(0).upper())), text)
        out.append(re.sub(r"\s*,\s*", ",", re.sub(r"\s+", " ", text)))
    return "".join(out).strip()


def drop_optional_nodes(header: str) -> str:
    """Drop the default nodes of SCPI that may be left out: SOUR:VOLT:LEV:IMM 1 is VOLT 1, OUTP:STAT ON is OUTP ON.

    A numeric suffix 1 is the default and goes (TRIG1:MODE is TRIG:MODE). Then a leading SOUR or SENS without a
    number goes, and LEV, IMM, AMPL and STAT anywhere but at the start.
    """
    query = header.endswith("?")
    nodes = [re.sub(r"^([A-Z]+)1$", r"\1", node) for node in header.rstrip("?").split(":")]
    if len(nodes) > 1 and nodes[0] in LEADING_DEFAULT_NODES:
        nodes = nodes[1:]
    nodes = nodes[:1] + [node for node in nodes[1:] if node not in DEFAULT_NODES]
    return ":".join(nodes) + ("?" if query else "")


def split_chained(command: str) -> list[str]:
    """Split commands chained with ';', but not at a ';' inside a quoted string (DISP:TEXT "A;B")."""
    pieces = [""]
    for index, part in enumerate(re.split(r"(\"[^\"]*\"|'[^']*')", command)):
        if index % 2:  # a quoted string
            pieces[-1] += part
            continue
        first, *rest = part.split(";")
        pieces[-1] += first
        pieces += rest
    return pieces


def normalize_command(command: str) -> list[str]:
    """Normalize a text command; chained commands become several."""
    commands = []
    for chained in split_chained(command):
        part = chained.strip()
        if not part:
            continue
        header, _, arguments = part.partition(" ")
        if header.startswith(("*", ":")) or re.fullmatch(r"[A-Za-z][\w:]*\??", header):
            header = drop_optional_nodes(normalize_header(header))
        commands.append(f"{header} {normalize_arguments(arguments)}".strip())
    return commands


def normalize_event(kind: str, text: str) -> list[str]:
    """Return the comparable form of one trace event; empty for events that are not compared."""
    if kind not in COMPARED_KINDS:
        return []
    if kind == "WB":
        # bytes that are text (a SCPI command over a socket) compare like text written to a port
        data = ast.literal_eval(text)
        command = as_text(data) if isinstance(data, bytes) else None
        if command is not None:
            kind, text = "W", command.strip(LINE_BREAKS)
    if kind == "W":
        return [f"W {command}" for command in normalize_command(text)]
    if kind in ("R", "RB"):
        return [kind]
    if kind == "E":
        return [f"E {text.split(':', 1)[0]}"]
    if kind in ("C", "S", "G", "V"):
        return [f"{kind} {NUMBER.sub(canonical_number, text)}"]
    return [f"{kind} {text}"]


def normalize(events: list[list[str]]) -> list[tuple[str, str, str]]:
    """Return (step, comparable text, original text) for every compared event."""
    out: list[tuple[str, str, str]] = []
    for step, kind, text in events:
        for normalized in normalize_event(kind, text):
            # one answer read in several pieces (header, length, data, terminator) is one read
            if normalized in ("R", "RB") and out and out[-1][0] == step and out[-1][1] == "R":
                continue
            out.append((step, "R" if normalized == "RB" else normalized, f"{kind} {text}"))
    return out


@dataclass
class Difference:
    """One difference between the old and the new trace."""

    kind: str  # missing, added, changed, moved
    step: str
    old: str = ""
    new: str = ""
    new_step: str = ""

    def __str__(self) -> str:
        if self.kind == "changed":
            return f"{self.step}: changed {self.old!r} -> {self.new!r}"
        if self.kind == "moved":
            where = f"{self.step} -> {self.new_step}" if self.new_step != self.step else f"{self.step}, reordered"
            return f"{where}: moved {self.old!r}"
        text = self.old if self.kind == "missing" else self.new
        return f"{self.step}: {self.kind} {text!r}"


def steps_in_order(old: list[tuple[str, str, str]], new: list[tuple[str, str, str]]) -> list[str]:
    """Return the steps of both traces in the order they happen."""
    steps: list[str] = []
    for step, _, _ in old + new:
        if step not in steps:
            steps.append(step)
    return steps


def compare(old_events: list[list[str]], new_events: list[list[str]]) -> list[Difference]:
    """List the differences between two traces, per lifecycle step; an event that only moved is reported once."""
    old = normalize(old_events)
    new = normalize(new_events)
    differences: list[Difference] = []
    for step in steps_in_order(old, new):
        a = [e for e in old if e[0] == step]
        b = [e for e in new if e[0] == step]
        matcher = difflib.SequenceMatcher(a=[e[1] for e in a], b=[e[1] for e in b], autojunk=False)
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "equal":
                continue
            olds, news = drop_loose_matches(a[i1:i2], b[j1:j2])
            for o in olds:
                # the same command with other arguments is a change; anything else is missing and added
                match = next((n for n in news if loosely_equal(header_of(n[1]), header_of(o[1])) and o[1] != "R"), None)
                if match is None:
                    differences.append(Difference("missing", step, old=o[1]))
                else:
                    news.remove(match)
                    differences.append(Difference("changed", step, o[1], match[1]))
            differences += [Difference("added", step, new=n[1]) for n in news]
    return drop_lone_reads(merge_moves(differences))


def header_of(event: str) -> str:
    """Return the kind and header of a normalized event, e.g. 'W VOLT' of 'W VOLT 1'."""
    return " ".join(event.split(" ", 2)[:2])


def drop_lone_reads(differences: list[Difference]) -> list[Difference]:
    """Drop reads that differ only because their query differs, which is reported already.

    A read answers the query before it: a query that is missing, added or moved comes with its read, so the read is
    not reported again. Per step and kind, at most as many reads are dropped as queries differ in the same way; a
    read beyond that (one more or one less read than the queries explain) stays in the result.
    """
    explained: dict[tuple[str, str], int] = {}
    for d in differences:
        if d.kind == "changed" and ("?" in d.old) != ("?" in d.new):
            kind = "missing" if "?" in d.old else "added"  # a query became a command, or the other way round
        elif d.kind in ("missing", "added", "moved") and "?" in (d.old or d.new):
            kind = d.kind
        else:
            continue
        explained[d.step, kind] = explained.get((d.step, kind), 0) + 1
    result = []
    for difference in differences:
        key = (difference.step, difference.kind)
        if (difference.old or difference.new) == "R" and explained.get(key, 0) > 0:
            explained[key] -= 1
            continue
        result.append(difference)
    return result


TOKEN = re.compile(r"([A-Z_]+)(\d*)")


def loosely_equal(a: str, b: str) -> bool:
    """Whether two normalized events differ only in how far mnemonics are spelled out (DAT and DATA, WFM and WFMO).

    Instruments define their own short forms (Tektronix DATa, WFMOutpre), so a mnemonic matches another one that
    it starts or that starts it, if both have at least three letters and the same number suffix.
    """
    if a == b:
        return True
    parts_a, parts_b = re.split(r"([^A-Z_\d]+)", a), re.split(r"([^A-Z_\d]+)", b)
    if len(parts_a) != len(parts_b):
        return False
    for x, y in zip(parts_a, parts_b, strict=True):
        if x == y:
            continue
        mx, my = TOKEN.fullmatch(x), TOKEN.fullmatch(y)
        if not (mx and my) or mx.group(2) != my.group(2):
            return False
        short, long = sorted((mx.group(1), my.group(1)), key=len)
        if len(short) < 3 or not long.startswith(short):  # noqa: PLR2004 - three letters, the shortest SCPI form
            return False
    return True


def drop_loose_matches(
    olds: list[tuple[str, str, str]],
    news: list[tuple[str, str, str]],
) -> tuple[list[tuple[str, str, str]], list[tuple[str, str, str]]]:
    """Remove the pairs of a changed block that are loosely equal, keeping the order of the rest."""
    remaining = list(news)
    kept_old = []
    for old in olds:
        match = next((new for new in remaining if loosely_equal(old[1], new[1])), None)
        if match is None:
            kept_old.append(old)
        else:
            remaining.remove(match)
    return kept_old, remaining


def merge_moves(differences: list[Difference]) -> list[Difference]:
    """Report a command that is missing in one place and added in another (or changed into it) as moved."""
    result: list[Difference] = []
    added = [d for d in differences if d.kind == "added"]
    used: set[int] = set()
    for difference in differences:
        if difference.kind == "missing":
            match = next((d for d in added if id(d) not in used and loosely_equal(d.new, difference.old)), None)
            if match is not None:
                used.add(id(match))
                result.append(Difference("moved", difference.step, old=difference.old, new_step=match.step))
                continue
        if difference.kind == "added" and id(difference) in used:
            continue
        result.append(difference)
    return [d for d in result if not (d.kind == "added" and id(d) in used)]


def format_trace(result: dict[str, Any]) -> str:
    """Write a trace as text: a header, then one event per line as step, kind and text, separated by tabs."""
    lines = [f"# driver: {result['driver']}"]
    parameters = [f"# parameter: {key} = {value!r}" for key, value in result.get("parameters", {}).items()]
    for path, placeholder in result.get("paths", {}).items():
        parameters = [line.replace(path, placeholder) for line in parameters]
    lines += parameters
    lines += [f"{step}\t{kind}\t{escape(text)}" for step, kind, text in result["events"]]
    return "\n".join(lines) + "\n"


def escape(text: str) -> str:
    """Keep an event on one line: escape backslashes, line breaks and tabs."""
    return text.replace("\\", "\\\\").replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t")


def parse_trace(text: str) -> list[list[str]]:
    """Read the events of a trace written by format_trace."""
    events = []
    # escape() keeps line breaks out of the events; split only at them (splitlines() also splits at \x0c, \x85, ...)
    for raw_line in text.split("\n"):
        line = raw_line.removesuffix("\r")
        if not line or line.startswith("#"):
            continue
        step, kind, payload = line.split("\t", 2)
        payload = re.sub(r"\\([\\nrt])", lambda m: {"\\": "\\", "n": "\n", "r": "\r", "t": "\t"}[m.group(1)], payload)
        events.append([step, kind, payload])
    return events
