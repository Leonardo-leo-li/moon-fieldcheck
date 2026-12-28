"""Pass DOCX field events over stdin to the local MoonBit/Node comparator."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
from docx_events import DocxError, read_events, read_sections


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise DocxError("Expected before.docx after.docx [--notes] [--html new-report.html].")


def compare(before, after, html=None, *, notes=False):
    args = []
    if html is not None:
        output = Path(html)
        if (output.suffix.lower() not in (".html", ".htm") or output.is_symlink()
                or output.exists() or not output.parent.is_dir()):
            raise DocxError("Choose a new .html file in an existing directory.")
        args = ["--html", str(output.absolute())]
    if notes:
        payload = {"notes": {}}
        for side, path in (("before", before), ("after", after)):
            sections = read_sections(path)
            payload[side] = sections.pop("body")
            payload["notes"][side] = sections
    else:
        payload = {"before": read_events(before), "after": read_events(after)}
    node = shutil.which("node.exe" if sys.platform == "win32" else "node")
    script = Path(__file__).resolve().with_name("compare.cjs")
    if not node or not script.is_file():
        raise DocxError("Node.js or the local comparator is missing.")
    result = subprocess.run(
        [node, str(script)] + args,
        input=json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60, check=False,
    )
    if result.returncode:
        raise DocxError("Comparison failed. Check the local build and event limits.")
    return result.stdout


def main(argv=None):
    parser = _Parser(prog="compare.py", description=__doc__)
    parser.add_argument("before")
    parser.add_argument("after")
    parser.add_argument("--html", metavar="NEW_REPORT")
    parser.add_argument("--notes", action="store_true",
                        help="also compare anchored footnotes and endnotes in separate sections")
    try:
        args = parser.parse_args(argv)
        sys.stdout.buffer.write(compare(args.before, args.after, args.html, notes=args.notes))
        return 0
    except DocxError as error:
        print("MoonFieldCheck:", error, file=sys.stderr)
    except (OSError, ValueError, subprocess.SubprocessError):
        print("MoonFieldCheck: File or comparator error.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
