"""An offline overview for the owner. Never copy a private research set to the repo."""
from __future__ import annotations

from html import escape
import json
from pathlib import Path
import tempfile
from urllib.parse import quote

from briefing import collect, photo, ref, SEEDS
from likeness import VIEWS
from runner import sha

N = SEEDS[0]
LINKS = ("near", "survival", "street", "finish", "brim", "sunglasses",
         "room", "repeat", "take", "focus", "neighbour", "lenses",
         "changes", "contact", "ordinary", "landing")
VIEWS_TO_SHOW = {
    "crossing": photo("Street crossing", "TV", "crossing", 706201, "quarter", "post"),
    "source": ref("beach"),
    "five": photo("All areas · 5 steps", "MHR", "beach", N, "close_short", "post"),
    "release": photo("Crowd · 3 steps", "MHR", "beach", N, "visitors_short", "post"),
    "noz": photo("Klein only", "WL", "leaves", N, "mild", "off"),
    "light": photo("Light · 0.15", "WL", "leaves", N, "mild", "post"),
    "old": photo("Earlier · 0.33", "WL", "leaves", N, "old", "post"),
    "missing": photo("Left out", "MGL", "plaza", N, "visitors_watch_off", "post"),
    "present": photo("Named", "MGL", "plaza", N, "visitors_watch_on", "post"),
    "sunlit": photo("Before Alex", "LS", "sunset", N, "off", "source"),
    "shade": photo("After Alex", "LS", "sunset", N, "off", "post"),
    "try": photo("Adjusted", "LSG", "sunset", N, "rolloff", "post"),
    "profile": photo("Original pose", "GZ", "bookshop", 162, "full", "source"),
    "direct": photo("Words alone", "GZ", "bookshop", 162, "direct"),
    "target": photo("Eye guide", "GZ", "bookshop", 162, "full"),
    "dress": photo("Direct request", "MI", "beach", N, "instruction"),
}


def resolve(data):
    """Only show the report together with all of its supporting comparisons."""
    available = {p["key"] for p in collect(data)}
    if not set(LINKS).issubset(available):
        return {}
    rows = {tuple(str(row[k]) for k in ("batch", "scene", "seed", "variant")): row
            for row in data if row.get("batch") != "archive"}
    out = {}
    for key, (title, case, stage) in VIEWS_TO_SHOW.items():
        row = rows.get(case)
        if not row or stage not in row["outputs"]:
            return {}
        out[key] = (title, row["outputs"][stage], row["digests"][stage])
    out["portrait"] = ("Alex input", "review-persona/persona_front_neutral.png", VIEWS[0][3])
    return out


def checked(root, path, digest):
    local = root / path
    if (Path(path).is_absolute() or local.is_symlink() or ".." in Path(path).parts
            or not local.resolve().is_relative_to(root.resolve()) or not local.is_file()
            or sha(local) != digest):
        raise ValueError(f"Check file {path}")
    return escape(quote(str(path), safe="/-._"), quote=True)


def write_recap(root, data, review=0):
    pages = resolve(data)
    if not pages or not (root / "review-persona/persona_front_neutral.png").is_file():
        return False
    html = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    for key, (label, path, digest) in pages.items():
        url = checked(root, path, digest)
        html = html.replace("{{" + key + "}}", url)
        html = html.replace("{{" + key + "_title}}", escape(label))
    notes = root / "library/summary.json"
    citation = ""
    if notes.is_file() and (root / "library/index.html").is_file():
        fields = json.loads(notes.read_text())
        count = int(fields["annotated"])
        citation = f'<a href="library/index.html">Source library · {count:,} notes</a>'
    html = html.replace("{{library}}", citation)
    proof = root / "take-two.html"
    link = ""
    if proof.is_file() and not proof.is_symlink() and 'content="alexlab-take-two"' in proof.read_text():
        link = '<p><a href="take-two.html">Open the Take Two test photos</a> to compare the brush, eyewear check and both face edits.</p>'
    corrected=root/"take-two-frames.html"
    if corrected.is_file() and not corrected.is_symlink() and 'content="alexlab-take-two"' in corrected.read_text():
        link+='<p><a href="take-two-frames.html">See the eyewear fix</a> on the same scenes.</p>'
    findings=root/"findings.html"
    if (findings.is_file() and not findings.is_symlink() and
            '"key":"shade"' in findings.read_text()):
        link+=('<p><a href="findings.html#shade">Try Alex Shade</a> for a fourth output '
               'when a face looks too evenly lit. For a small explicit request, try '
               '<strong>manual</strong> with <strong>Keep General Edit after photo release</strong> on. '
               'Both plaza runs asked to remove the glasses.</p>')
    html = html.replace("{{proof}}",link)
    compare=""
    if (findings.is_file() and not findings.is_symlink() and
            '"key":"compare"' in findings.read_text()):
        compare='<a href="findings.html#compare">Compare 017 and Take Two ↗</a>'
    html=html.replace("{{compare}}",compare)
    impression = f'<a href="impressions.html">Rate {review} photos</a>' if review else ''
    html = html.replace("{{impression}}",impression)
    if "{{" in html or any(f'href="findings.html#{k}"' not in html for k in LINKS):
        raise ValueError("Check recap placeholders and chapter links")
    out = root / "start.html"
    if out.is_symlink() or (out.exists() and 'content="alexlab-recap"' not in out.read_text()):
        raise FileExistsError(out)
    with tempfile.NamedTemporaryFile("w", dir=root, delete=False, encoding="utf-8") as file:
        file.write(html)
        temp = Path(file.name)
    temp.replace(out)
    return True
