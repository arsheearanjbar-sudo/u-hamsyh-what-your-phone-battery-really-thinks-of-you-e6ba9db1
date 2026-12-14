#!/usr/bin/env python3
"""What your phone battery really thinks of you.

A tiny, self-contained entry for the make.fun bounty
``u-hamsyh-what-your-phone-battery-really-thinks-of-you-e6ba9db1``.

The program writes a single, exact one-liner -- the battery's
deadpan verdict at 3% -- to ``/output/entry.txt`` (UTF-8, one line).

Behaviour, in order:

* The line is validated before anything touches the disk:
  it must be between 1 and 200 characters long and at most
  25 words.  If validation fails the program exits with an
  error instead of writing a bad entry.
* The write is atomic: the text goes to a temporary file in
  the destination directory first, is flushed and fsynced,
  and is then moved into place with ``os.replace`` so a
  reader never sees a half-written file.
* If ``/output`` cannot be created or written (for example
  when running locally without permission), the program
  falls back to ``./output/entry.txt`` relative to the
  current working directory.
* An optional ``argv[1]`` overrides the destination path
  entirely -- handy for testing without touching ``/output``.
* After writing, the file is re-read and compared byte for
  byte with the expected content; any mismatch is an error.
* A short confirmation (path, character and word counts)
  is printed to stdout on success.

Exit codes: ``0`` on success (written and verified); ``1``
on any validation, write, or verification failure, with a
single ``error: ...`` line on stderr explaining the cause.
The fallback note (when ``/output`` is unwritable) also goes
to stderr, so stdout stays a clean one-line confirmation.

No third-party dependencies: standard library only.
"""

import os
import sys
import tempfile

# The exact entry line.  Keep it on one line, no trailing spaces.
ENTRY_LINE = (
    "3% left: you watched forty minutes of morning routines, "
    "then snoozed me nine times."
)

# Default destination used by the grader / bounty harness.
DEFAULT_OUTPUT = "/output/entry.txt"

# Local fallback when the default destination is not writable.
FALLBACK_OUTPUT = os.path.join(".", "output", "entry.txt")

# Validation limits for the entry line.
MIN_CHARS = 1
MAX_CHARS = 200
MAX_WORDS = 25


def validate_line(line):
    """Check the entry line against the bounty limits.

    Returns a ``(char_count, word_count)`` tuple on success and
    raises ``ValueError`` with a clear message otherwise.  The
    line must be a single line (no newline characters), between
    ``MIN_CHARS`` and ``MAX_CHARS`` characters, and no more than
    ``MAX_WORDS`` whitespace-separated words.
    """
    if "\n" in line or "\r" in line:
        raise ValueError("entry must be a single line, found a newline")
    if line != line.strip():
        raise ValueError(
            "entry must not have leading or trailing whitespace"
        )
    if not line.strip():
        raise ValueError("entry must not be empty or whitespace only")
    char_count = len(line)
    if not MIN_CHARS <= char_count <= MAX_CHARS:
        raise ValueError(
            "entry is %d chars, must be %d-%d"
            % (char_count, MIN_CHARS, MAX_CHARS)
        )
    word_count = len(line.split())
    if word_count > MAX_WORDS:
        raise ValueError(
            "entry is %d words, must be at most %d" % (word_count, MAX_WORDS)
        )
    return char_count, word_count


def write_atomically(path, text):
    """Write ``text`` to ``path`` atomically as UTF-8.

    The parent directory is created if needed.  Content is
    written to a temporary file in the same directory, flushed,
    fsynced, and then renamed over the destination with
    ``os.replace`` (atomic on the same filesystem).  On any
    failure the temporary file is cleaned up and the original
    exception propagates to the caller.
    """
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(
        dir=directory, prefix=".entry-", suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
    except BaseException:
        # Never leave a stray temp file behind on failure.
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


def verify_written(path, expected_text):
    """Re-read ``path`` and confirm it matches ``expected_text``.

    Raises ``RuntimeError`` if the bytes on disk differ from
    what we intended to write, so a silent corruption or a
    racing writer is caught immediately.
    """
    with open(path, "r", encoding="utf-8", newline="") as handle:
        actual = handle.read()
    if actual != expected_text:
        raise RuntimeError(
            "verification failed for %s: expected %r, found %r"
            % (path, expected_text, actual)
        )


def choose_destination(argv):
    """Return ``(path, is_explicit)`` for the output destination.

    An explicit ``argv[1]`` always wins.  Otherwise the default
    ``/output/entry.txt`` is used, with the local fallback
    handled by the caller if that proves unwritable.
    """
    if len(argv) > 1 and argv[1]:
        return argv[1], True
    return DEFAULT_OUTPUT, False


def main(argv=None):
    """Validate, write, verify, and report.  Returns an exit code."""
    if argv is None:
        argv = sys.argv

    try:
        char_count, word_count = validate_line(ENTRY_LINE)
    except ValueError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 1

    # Single line, terminated by exactly one newline.
    payload = ENTRY_LINE + "\n"

    destination, explicit = choose_destination(argv)
    try:
        write_atomically(destination, payload)
    except OSError as exc:
        if explicit:
            # The caller asked for this exact path; do not
            # silently write somewhere else instead.
            print(
                "error: cannot write to explicit path %s: %s "
                "(no fallback attempted)" % (destination, exc),
                file=sys.stderr,
            )
            return 1
        # Default location unavailable (permissions, read-only
        # filesystem, ...): fall back to a local output folder.
        print(
            "note: %s not writable (%s); falling back to %s"
            % (destination, exc, FALLBACK_OUTPUT),
            file=sys.stderr,
        )
        destination = FALLBACK_OUTPUT
        try:
            write_atomically(destination, payload)
        except OSError as fallback_exc:
            print(
                "error: cannot write to %s: %s"
                % (destination, fallback_exc),
                file=sys.stderr,
            )
            return 1

    try:
        verify_written(destination, payload)
    except (OSError, RuntimeError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 1

    print(
        "wrote %s (%d chars, %d words)"
        % (os.path.abspath(destination), char_count, word_count)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
