"""Checks that README.md's examples are held by cases in conformance/documents/readme/, and that the errors each output block of README.md and TUTORIAL.md shows are one case's errors, all of them, by code and path."""
import json
import pathlib
import re
import sys

DOCUMENTS = pathlib.Path("conformance/documents")
ONE_LINE = re.compile(r"^([a-z-]+): ([^\s:]+):(\d+):(\d+): (.+)$", re.M)
FRAMED = re.compile(r"^error\[([a-z-]+)\]: (.+)\n  --> ([^\s:]+):(\d+):(\d+)$", re.M)


def in_order(value):
    """A JSON value's text, its keys in the order written, so that values that order their keys differently differ."""
    return json.dumps(value, ensure_ascii=False)


def errors_said(output):
    """Each error an output block shows, on one line or framed for a terminal, as (code, fragment, message)."""
    said = [(code, fragment, message) for code, fragment, _, _, message in ONE_LINE.findall(output)]
    said += [(code, fragment, message) for code, message, fragment, _, _ in FRAMED.findall(output)]
    return said


def says(shown, error):
    """Whether an error an output block shows is a case's error: its code, and its path leading the message (CONTRIBUTING.md), or its fragment."""
    code, fragment, message = shown
    if code != error["code"]:
        return False
    if "path" in error:
        return message.startswith(f"{error['path']}: ")
    return error.get("fragment", fragment) == fragment


def all_said(shown, errors):
    """Whether the errors an output block shows are these errors, each once."""
    if not shown:
        return not errors
    first, rest = shown[0], shown[1:]
    return any(says(first, error) and all_said(rest, errors[:index] + errors[index + 1:]) for index, error in enumerate(errors))


def codes_listed():
    """The error codes SPEC Appendix C lists."""
    spec = pathlib.Path("SPEC.md").read_text(encoding="utf-8")
    return set(re.findall(r"^\| `([a-z-]+)` \|", spec.split("## Appendix C.")[1], re.M))


def unread_errors(output, codes):
    """Each line of an output block that begins as an error does, with `error[` or a code and `: `, in neither form errors_said reads."""
    read = {match.start() for form in (ONE_LINE, FRAMED) for match in form.finditer(output)}
    lines = re.finditer(r"^.*$", output, re.M)
    return [line.group() for line in lines if line.start() not in read and (line.group().startswith("error[") or line.group().partition(": ")[0] in codes)]


class Guide:
    """A Markdown guide, and the folder of cases that holds what it shows."""

    def __init__(self, path, cases):
        self.path = path
        self.cases = cases
        self.text = pathlib.Path(path).read_text(encoding="utf-8")
        self.fragments = [fragment.read_text(encoding="utf-8") for fragment in cases.rglob("*.treadle")]
        expected = [json.loads(case_file.read_text(encoding="utf-8")) for case_file in cases.rglob("expected.json")]
        self.values = {in_order(case["value"]) for case in expected if "value" in case}
        self.case_errors = [case["errors"] for case in expected]

    def blocks(self, language):
        """Each fenced block whose info string is `language`, as its text."""
        found = re.findall(r"^```(\w*)\n(.*?)^```$", self.text, re.M | re.S)
        return [text for info, text in found if info == language]

    def unheld_examples(self):
        failures = [f"{self.path}'s example is in no case of {self.cases}:\n{example}" for example in self.blocks("treadle") if not any(example in fragment for fragment in self.fragments)]
        failures += [f"{self.path}'s value is no case's in {self.cases}:\n{value}" for value in self.blocks("json") if in_order(json.loads(value)) not in self.values]
        return failures

    def unheld_outputs(self, codes):
        failures = []
        for output in self.blocks(""):
            said = errors_said(output)
            if said and not any(all_said(said, errors) for errors in self.case_errors):
                failures.append(f"{self.path}'s errors are not one case's errors, all of them, in {self.cases}:\n{output}")
            failures += [f"{self.path}'s error is in neither form an error is written in: {line}" for line in unread_errors(output, codes)]
        return failures


def main():
    readme = Guide("README.md", DOCUMENTS / "readme")
    tutorial = Guide("TUTORIAL.md", DOCUMENTS / "tutorial")
    codes = codes_listed()
    failures = readme.unheld_examples() + readme.unheld_outputs(codes) + tutorial.unheld_outputs(codes)
    if failures:
        print("\n".join(failures))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
