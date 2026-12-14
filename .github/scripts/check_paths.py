"""Checks that every path .gitattributes and .gitignore name, beyond a bare pattern, is in the tree."""
import pathlib
import sys
import unicodedata

FILES = (".gitattributes", ".gitignore")


def same_name(left, right):
    """Whether two names are one after NFC, as a file system may store either form."""
    return unicodedata.normalize("NFC", left) == unicodedata.normalize("NFC", right)


def names_something(path):
    place = pathlib.Path(".")
    for part in path.split("/"):
        place = next((child for child in place.iterdir() if same_name(child.name, part)), None) if place.is_dir() else None
        if place is None:
            return False
    return True


def paths_named(file):
    """Yields each line's path that holds a `/` between two names, with the line's place."""
    for number, line in enumerate(pathlib.Path(file).read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip() or line.startswith("#"):
            continue
        path = line.split()[0].removesuffix("/**").strip("/")
        if "/" in path:
            yield f"{file}:{number}", path


def main():
    failures = [f"{where}: {path} names nothing in the tree" for file in FILES for where, path in paths_named(file) if not names_something(path)]
    if failures:
        print("\n".join(failures))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
