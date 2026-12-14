"""Checks that SPEC Appendix B prints each core/ fragment as it is."""
import pathlib
import re
import sys


def main():
    spec = pathlib.Path("SPEC.md").read_text(encoding="utf-8")
    appendix = spec[spec.index("## Appendix B"):spec.index("## Appendix C")]
    printed = dict(re.findall(r"\*\*`(\w+)`\*\*.*?```treadle\n(.*?)```", appendix, re.S))
    failures = []
    for path in sorted(pathlib.Path("core").glob("*.treadle")):
        if printed.pop(path.stem, None) != path.read_text(encoding="utf-8"):
            failures.append(f"SPEC Appendix B does not print {path} as it is")
    failures += [f"SPEC Appendix B prints `{name}`, which core/ does not hold" for name in printed]
    if failures:
        print("\n".join(failures))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
