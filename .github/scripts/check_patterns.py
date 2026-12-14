"""Checks that each case in conformance/patterns.tsv is three tab-separated fields, as its header describes."""
import pathlib
import sys

PATTERNS = pathlib.Path("conformance/patterns.tsv")
VERDICTS = {"match", "reject", "refuse"}


def fault(fields):
    if len(fields) != 3 or fields[0] not in VERDICTS:
        return "not a verdict, a pattern, and a subject or a phrase, tab-separated"
    if fields[0] == "refuse" and not fields[2]:
        return "a refusal names no phrase of its error's message"
    return None


def main():
    failures = []
    for number, line in enumerate(PATTERNS.read_text(encoding="utf-8").split("\n"), start=1):
        if line and not line.startswith("#") and (why := fault(line.split("\t"))):
            failures.append(f"{PATTERNS}:{number}: {why}: {line}")
    if failures:
        print("\n".join(failures))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
