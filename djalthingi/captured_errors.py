"""
Collects errors that occur while updating, so that the updating can move on and the errors can be
shown once everything is done.

Errors with the same cause (same exception type, message and place of origin) are grouped into a
single entry, so that one broken thing that is encountered from many places is only shown once.
"""

import traceback
from contextlib import contextmanager
from dataclasses import dataclass
from dataclasses import field

# How many descriptions of what was being processed are kept per entry.
MAX_CONTEXTS_PER_ENTRY = 5


@dataclass
class CapturedError:
    exc_type: str
    message: str
    origin: str
    traceback: str
    count: int = 0
    contexts: list = field(default_factory=list)


_entries: dict = {}
_total = 0


def clear_captured_errors():
    global _total
    _entries.clear()
    _total = 0


def get_captured_error_count():
    """Total number of captured errors, including repeated ones."""
    return _total


@contextmanager
def capture_errors(description):
    """
    Records any `Exception` raised inside the block, described by `description`, and carries on
    with whatever comes after the block. Interruptions (KeyboardInterrupt, SystemExit) pass through.
    """
    try:
        yield
    except Exception as ex:
        _record(description, ex)


def _record(description, ex):
    global _total

    frames = traceback.extract_tb(ex.__traceback__)
    origin = "%s:%d" % (frames[-1].filename, frames[-1].lineno) if frames else "?"
    key = (type(ex).__name__, str(ex), origin)

    entry = _entries.get(key)
    if entry is None:
        entry = CapturedError(
            exc_type=type(ex).__name__,
            message=str(ex),
            origin=origin,
            traceback="".join(traceback.format_exception(ex)),
        )
        _entries[key] = entry

    entry.count += 1
    if (
        len(entry.contexts) < MAX_CONTEXTS_PER_ENTRY
        and description not in entry.contexts
    ):
        entry.contexts.append(description)

    _total += 1

    # Shown immediately as well, so that a long run doesn't hide that something went wrong.
    print("ERROR (captured, continuing): %s: %s: %s" % (description, entry.exc_type, ex))


def format_captured_errors():
    """Human-readable report of all captured errors, or an empty string if there are none."""
    if not _entries:
        return ""

    separator = "=" * 78
    lines = [
        separator,
        "%d error(s) occurred (%d distinct cause(s)) during the update:"
        % (_total, len(_entries)),
        separator,
    ]
    for number, entry in enumerate(_entries.values(), start=1):
        lines.append("")
        lines.append("[%d] %s: %s" % (number, entry.exc_type, entry.message))
        lines.append("    Occurred %d time(s), first raised at %s" % (entry.count, entry.origin))
        lines.append("    While processing:")
        for context in entry.contexts:
            lines.append("      - %s" % context)
        if entry.count > len(entry.contexts):
            lines.append("      - ...and others")
        lines.append("    Traceback of first occurrence:")
        for line in entry.traceback.rstrip().splitlines():
            lines.append("      " + line)
    lines.append("")
    lines.append(separator)

    return "\n".join(lines)
