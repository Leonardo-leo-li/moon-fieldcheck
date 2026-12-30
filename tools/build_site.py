"""Build the static comparison from synthetic DOCX, never from a user's folder."""
from copy import deepcopy
from html import escape
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
import zipfile

from compare import compare
from docx_events import read_sections
from make_examples import WORD as W, make_examples

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "tools/site"
BUILD = ROOT / "_build"
REPO = "https://github.com/Leonardo-leo-li/moon-fieldcheck"
CASES = ("05_swap", "same_uri", "new_id", "cross", "duplicate", "standard")


def contents(path):
    with zipfile.ZipFile(path) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def write_example(path, parts):
    # Set the member timestamps explicitly so repeated builds are comparable.
    with zipfile.ZipFile(path, "w") as out:
        for name, data in sorted(parts.items()):
            info = zipfile.ZipInfo(name)
            info.create_system = 0
            out.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED)


def revision(base, key):
    """Edit a single synthetic note, retaining the visible [7] in the first cases."""
    parts = dict(base)
    foot = ET.fromstring(parts["word/footnotes.xml"])
    blocks = {b.get(W + "id"): b for b in foot}
    original = blocks["13"]
    paragraph = original.findall(W + "p")[1]
    if key in ("05_swap", "same_uri", "new_id"):
        fragments = list(paragraph.iter(W + "instrText"))
        instruction = "".join(node.text for node in fragments)
        prefix, payload = instruction.split("CSL_CITATION ")
        field = json.loads(payload)
        item = field["citationItems"][0]
        if key == "new_id":
            field["citationID"] = "rebuilt"
        else:
            item["id"] = item["itemData"]["id"] = 108
            if key == "05_swap":
                item["uris"][0] = item["uris"][0].replace("SYNTH007", "SYNTH008")
                item["itemData"]["title"] = "Synthetic example 8"
        text = prefix + "CSL_CITATION " + json.dumps(field, separators=(",", ":")) + " "
        for node, value in zip(fragments, [text[:13], text[13:75], text[75:]]):
            node.text = value
        assert len(fragments) == 3 and next(paragraph.iter(W + "t")).text == "[7]"
    elif key == "cross":
        end = ET.fromstring(parts["word/endnotes.xml"])
        target = next(b for b in end if b.get(W + "id") == "9")
        original.remove(paragraph)
        target.append(paragraph)
        parts["word/endnotes.xml"] = ET.tostring(end, "utf-8", xml_declaration=True)
    elif key == "duplicate":
        # One duplicate ID obscures a missing citation in this region only.
        original.append(deepcopy(paragraph))
        p = blocks["31"].find(W + "p")
        for run in list(p)[1:]:
            p.remove(run)
        body = ET.fromstring(parts["word/document.xml"])
        p = body.find(W + "body").findall(W + "p")[2]
        p.remove(p.find(W + "fldSimple"))
        parts["word/document.xml"] = ET.tostring(body, "utf-8", xml_declaration=True)
    else:
        raise ValueError(key)
    parts["word/footnotes.xml"] = ET.tostring(foot, "utf-8", xml_declaration=True)
    return parts


def page(data):
    ref = os.environ.get("GITHUB_SHA", "")
    if not re.fullmatch("[0-9a-f]{40}", ref):
        ref = "main"
    core = Path(os.getenv("MOON_HOME", str(Path.home() / ".moon"))) / "lib/core"
    notices = "\n\n".join(p.read_text("utf-8") for p in
                           (ROOT / "LICENSE", core / "LICENSE", core / "NOTICE"))
    engine = (BUILD / "js/release/build/preview/preview.js").read_text("utf-8")
    events = json.dumps(data, separators=(",", ":")).replace("<", r"\u003c")
    ui = (SITE / "ui.js").read_text("utf-8")
    if "</script" in (engine + ui).lower():
        raise ValueError("Unexpected script terminator")
    values = dict(REPO=REPO, REF=ref, LABEL=ref[:7], NOTICES=escape(notices),
                  ENGINE=engine, EVENTS=events, UI=ui)
    return re.sub(r"@@([A-Z]+)@@", lambda m: values[m[1]],
                  (SITE / "index.html").read_text("utf-8"))


def main():
    BUILD.mkdir(exist_ok=True)
    dest = BUILD / "pages"
    dest.mkdir(exist_ok=True)
    allowed = {"index.html"} | {n + ".docx" for n in ("before", *CASES)}
    if any(p.is_symlink() or not p.is_file() or p.name not in allowed for p in dest.iterdir()):
        raise ValueError("Unexpected output in _build/pages")
    with TemporaryDirectory(dir=BUILD) as work:
        a, b = make_examples(work, notes=True)
        base, standard = contents(a), contents(b)
        before = dest / "before.docx"
        write_example(before, base)
        # The generated cards describe the entire fixture, even in body-only mode.
        # Count known synthetic markers separately from the live comparison.
        data = {"before": read_sections(before), "totals": {}}
        data["totals"]["before"] = sum(v.count(b"CSL_CITATION") for v in base.values())
        checks = {}
        for key in CASES:
            after = dest / (key + ".docx")
            parts = standard if key == "standard" else revision(base, key)
            write_example(after, parts)
            data["totals"][key] = sum(v.count(b"CSL_CITATION") for v in parts.values())
            data[key] = read_sections(after)
            checks[key] = [json.loads(compare(before, after, notes=mode)) for mode in (False, True)]
        (dest / "index.html").write_bytes(page(data).encode())
        # CLI reference reports stay outside the site. The page recomputes on each change.
        (BUILD / "site-check.json").write_bytes(json.dumps(checks).encode())
    print("Built _build/pages from seven synthetic DOCX fixtures")


if __name__ == "__main__":
    main()
