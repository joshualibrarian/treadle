"""Checks that each case in conformance/documents/ is laid out as conformance/README.md describes."""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path("conformance/documents")
CORE = pathlib.Path("core")
LIBRARY_COPY = ROOT / "12.5-the-standard-library/a-bundle-of-exactly-the-library-s-fragments-loads-as-it-is"
# Cases whose JSON keeps a layout of its own: on one line, escaped, or a number as it is written.
OWN_LAYOUT = {
    "11-safety-totality-and-budgets/a-list-nested-exactly-to-the-depth-loads",
    "11-safety-totality-and-budgets/an-empty-list-or-struct-nested-exactly-to-the-depth-loads",
    "02.1-source-text/bidi-control-in-a-payload-is-text",
    "12.6-what-the-host-hands-in/a-number-the-host-hands-in-that-is-not-finite-has-no-treadle-meaning",
    "12.6-what-the-host-hands-in/a-number-written-with-a-fraction-or-an-exponent-is-a-float",
}
DOCUMENT_FOLDERS = {"readme", "tutorial"}
OPTIONS = {"budgets", "self", "imports", "constants", "runs", "schema", "reflect", "tags"}
RUN_KEYS = {"answers", "call", "with", "value", "errors"}
# A code in backticks, or a hyphenated code written bare.
CODE_NAMED = re.compile(r"`([a-z-]+)`|(?<![\w`-])([a-z]+(?:-[a-z]+)+)(?![\w`-])")


def slug(title):
    return re.sub(r"[^a-z0-9]+", "-", title.lower().replace("`", "")).strip("-")


def section_folders(spec):
    sections = re.findall(r"^### (\d+)\.(\d+) (.+)$", spec, re.M)
    chapters_with_sections = {chapter for chapter, _, _ in sections}
    folders = {f"{int(chapter):02d}.{section}-{slug(title)}" for chapter, section, title in sections}
    folders |= {
        f"{int(chapter):02d}-{slug(title)}"
        for chapter, title in re.findall(r"^## (\d+)\. (.+)$", spec, re.M)
        if chapter not in chapters_with_sections
    }
    return folders | DOCUMENT_FOLDERS


def codes_listed():
    """The error codes SPEC Appendix C lists."""
    spec = pathlib.Path("SPEC.md").read_text(encoding="utf-8")
    return set(re.findall(r"^\| `([a-z-]+)` \|", spec.split("## Appendix C.")[1], re.M))


def label(case):
    return case.relative_to(ROOT).as_posix()


def read(case, name):
    """Yields what is wrong with the layout of the case's JSON file `name`, and returns it parsed."""
    text = (case / name).read_text(encoding="utf-8")
    parsed = json.loads(text)
    if text != json.dumps(parsed, indent=2, ensure_ascii=False) + "\n" and label(case) not in OWN_LAYOUT:
        yield f"{name}: not two-space indented, unescaped, with a final newline"
    return parsed


def is_error(error):
    """Whether an error is {code, path}, {code, fragment} or {code}, each a string."""
    return "code" in error and set(error) - {"code"} in (set(), {"path"}, {"fragment"}) and all(isinstance(part, str) for part in error.values())


def errors_of(outcome):
    errors = outcome.get("errors", [])
    return errors if isinstance(errors, list) else []


def order(error):
    """Path, then fragment, then code, an absent one first, text compared by UTF-16 code unit."""
    return [(key in error, error.get(key, "").encode("utf-16-be", "surrogatepass")) for key in ("path", "fragment", "code")]


def case_directories(directory):
    if (directory / "expected.json").is_file() or any(path.is_file() for path in directory.glob("*.treadle")):
        return [directory]
    inner = sorted(path for path in directory.iterdir() if path.is_dir())
    return [case for child in inner for case in case_directories(child)]


SCHEMA_AT_ROOT = re.compile(r"^@schema\s*:", re.M)


def inner_bundles(case):
    """The directories in a case one of whose fragments writes `@schema` at its root: bundles of their own (SPEC §2.7), so cases of their own."""
    return [path for path in sorted(p for p in case.rglob("*") if p.is_dir())
            if any(SCHEMA_AT_ROOT.search(fragment.read_text(encoding="utf-8")) for fragment in path.glob("*.treadle"))]


def own_files(case, pattern):
    """The case's files matching `pattern`, at any depth, but for those of a bundle of its own within it."""
    inner = inner_bundles(case)
    return [path for path in sorted(case.rglob(pattern)) if not any(bundle == path.parent or bundle in path.parents for bundle in inner)]


def escapes(text, position, closer):
    """Whether the `\\` at `position` escapes what follows it: any character but a line end in a string, and only `` ` `` or `${` in a payload."""
    if closer == "`":
        return text.startswith(("`", "${"), position + 1)
    return closer == '"' and text[position + 1:position + 2] != "\n"


def comments(text):
    """Yields each `//` comment outside strings and payloads: its line, its text, and whether code precedes it."""
    line, position, closer = 1, 0, None
    while position < len(text):
        character = text[position]
        if character == "\n":
            line += 1
            if closer == '"':
                closer = None
        elif closer is not None:
            if character == "\\" and escapes(text, position, closer):
                position += 1
            elif text.startswith(closer, position):
                position += len(closer) - 1
                closer = None
        elif text.startswith("//", position):
            end = text.find("\n", position)
            end = len(text) if end < 0 else end
            yield line, text[position:end], text[text.rfind("\n", 0, position) + 1:position].strip() != ""
            position = end - 1
        elif text.startswith('"""', position):
            closer, position = '"""', position + 2
        elif character in '"`':
            closer = character
        position += 1


def codes_named(comment, trailing, codes):
    """The codes a comment names: in backticks, written bare with a hyphen, or, after code on its line, as its first word."""
    named = {quoted or bare for quoted, bare in CODE_NAMED.findall(comment)}
    if trailing and (first := re.match(r"/+\s*([a-z]+)\b", comment)):
        named.add(first.group(1))
    return named & codes


def comment_problems(case, expected_codes, codes):
    for fragment in own_files(case, "*.treadle"):
        for line, comment, trailing in comments(fragment.read_text(encoding="utf-8")):
            if unexpected := sorted(codes_named(comment, trailing, codes) - expected_codes):
                yield f"{fragment.relative_to(case).as_posix()}:{line}: the comment names {unexpected}, which the case does not expect"


def run_outcomes(options):
    """Yields what is wrong with each run options.json lists, and returns the runs as outcomes."""
    outcomes = []
    runs = options.get("runs", [])
    if not isinstance(runs, list):
        yield "options.json: `runs` is not a list"
        return outcomes
    for number, run in enumerate(runs, start=1):
        where = f"options.json run {number}"
        if not isinstance(run, dict):
            yield f"{where}: not an object"
            continue
        calls = "call" in run
        if set(run) - RUN_KEYS or calls != ("with" in run) or not (calls or "answers" in run):
            yield f"{where}: not {{answers, value | errors}}, nor {{answers?, call, with, value | errors}}"
        elif calls and not (
            isinstance(run["call"], list)
            and run["call"]
            and all(isinstance(key, str) for key in run["call"])
            and isinstance(run["with"], list)
        ):
            yield f"{where}: `call` is a path of keys, and `with` a list"
        outcomes.append((where, run, True))
    return outcomes


def outcome_problems(where, outcome, is_run, codes):
    errors = outcome.get("errors", [])
    if not isinstance(errors, list):
        yield f"{where}: `errors` is not a list"
        return
    if not is_run and not errors and "value" not in outcome:
        yield f"{where}: no `value` where there are no errors"
    elif is_run and not errors and "value" not in outcome and "errors" not in outcome:
        yield f"{where}: a run that exports nothing gives `errors`"
    if not all(isinstance(error, dict) and is_error(error) for error in errors):
        yield f"{where}: an error is {{code, path}}, {{code, fragment}} or {{code}}"
    elif errors != sorted(errors, key=order):
        yield f"{where}: errors not sorted by path, then fragment, then code"
    elif unknown := sorted({error["code"] for error in errors} - codes):
        yield f"{where}: codes not in SPEC Appendix C: {unknown}"


def problems(case, codes, folders, inner=False):
    """Yields each way the case departs from the layout conformance/README.md describes; `inner`, a bundle of its own within one."""
    folder = case.relative_to(ROOT).parts
    if not inner and (len(folder) != 2 or folder[0] not in folders):
        yield "not one level down, in the folder of a SPEC section, readme/ or tutorial/"
    if [path for path in own_files(case, "expected.json") if path.parent != case]:
        yield "an expected.json below the case"
    if not own_files(case, "*.treadle"):
        yield "no *.treadle fragment"
    try:
        expected = yield from read(case, "expected.json")
    except (OSError, ValueError) as error:
        yield f"expected.json: {error}"
        return
    if not isinstance(expected, dict) or set(expected) - {"value", "errors", "reflect"} or "errors" not in expected:
        yield "expected.json is not {errors, value?, reflect?}"
        return
    outcomes = [("expected.json", expected, False)]
    if (case / "options.json").exists():
        try:
            options = yield from read(case, "options.json")
        except ValueError as error:
            yield f"options.json: {error}"
            options = {}
        if not isinstance(options, dict):
            yield "options.json is not an object"
            options = {}
        if unknown := sorted(set(options) - OPTIONS):
            yield f"options.json: unknown keys {unknown}"
        imports = options.get("imports", {})
        if not isinstance(imports, dict):
            yield "options.json: `imports` is not an object"
        else:
            for name, where in imports.items():
                if not isinstance(where, str) or not (case / where).is_dir():
                    yield f"options.json: the import `{name}` names no directory in the case"
        runs = yield from run_outcomes(options)
        outcomes += runs
    for where, outcome, is_run in outcomes:
        yield from outcome_problems(where, outcome, is_run, codes)
    expected_codes = {error.get("code") for _, outcome, _ in outcomes for error in errors_of(outcome) if isinstance(error, dict)}
    yield from comment_problems(case, expected_codes, codes)


def library_copy_problems():
    """Yields each way the case that loads the standard library as a bundle departs from core/: each fragment is core/'s of its name, after the case's own first lines."""
    core = {path.name: path.read_text(encoding="utf-8") for path in CORE.glob("*.treadle")}
    copied = {path.name: path.read_text(encoding="utf-8") for path in LIBRARY_COPY.glob("*.treadle")}
    if set(copied) != set(core):
        yield f"{label(LIBRARY_COPY)}: its fragments are not core/'s, {sorted(core)}"
    for name in sorted(set(copied) & set(core)):
        if not copied[name].endswith(core[name]):
            yield f"{label(LIBRARY_COPY)}/{name}: does not end with core/{name}"


def main():
    codes = codes_listed()
    folders = section_folders(pathlib.Path("SPEC.md").read_text(encoding="utf-8"))
    cases = case_directories(ROOT)
    failures = [f"{label(case)}: {why}" for case in cases for why in problems(case, codes, folders)]
    failures += [f"{label(inner)}: {why}" for case in cases for inner in inner_bundles(case) for why in problems(inner, codes, folders, inner=True)]
    failures += [f"{name}: kept in OWN_LAYOUT, but no such case" for name in sorted(OWN_LAYOUT) if not (ROOT / name / "expected.json").is_file()]
    failures += list(library_copy_problems())
    if failures:
        print("\n".join(failures))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
