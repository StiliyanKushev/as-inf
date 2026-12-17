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
# Captions and lightness values refer to these inspected exports. A repeat at
# the same seed is not sufficient to substitute a new file under them.
LIVE = {
    "sunset-scene": "5101414919533a23bcb5835ad295f8fc72ee750d93fe75faca779481029b8e71",
    "sunset-portrait": "b4eea025c17c59fc14ee20a5ffe462c4f540873a1f20af98550bfda04824c68b",
    "sunset-light": "1f37e3c894fc57e91471ab93ecc8404376cf29e96dbefbadc3fbc71fe3712158",
    "sunset-shade": "752eaf9807fb820ed307a67c761b3c6181f80b79d0b9b821a9b42d079386fea4",
    "follow-light": "5b137d0e40ca1035d277fd782e7f3a83b258c06b1167ca417202460956781c1b",
    "edit-light": "a3dccb49e958c495eb004424dbc7f0903e4f1fb9ab38aa26561f1f342a8f919b",
}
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


def live_results(root, chapters):
    """Include the short visual update only for the study with these UI runs."""
    if not all('"key":"' + key + '"' in chapters for key in ("shade", "tail")):
        return ""
    folder = root / "shade"
    if folder.is_symlink() or not all((folder / (k + ".png")).is_file() for k in LIVE):
        return ""
    page = Path(__file__).with_name("recap_live.html").read_text(encoding="utf-8")
    for k, digest in LIVE.items():
        path = "shade/" + k + ".png"
        if sha(root / path) != digest:
            return ""
        page = page.replace("{{" + k + "}}", checked(root, path, digest))
    return page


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
    chapters = findings.read_text() if findings.is_file() and not findings.is_symlink() else ""
    live = live_results(root, chapters)
    html = html.replace("{{live}}", live)
    html = html.replace("{{jump}}", '<a href="#live">Two new controls ↗</a>' if live else "")
    html = html.replace("{{workflow}}","Alex Shade" if live else "Alex Light")
    html = html.replace("{{steps}}",
        "Leave guidance at five steps out of eight. For more variation, try four." if live else
        "Start with four guided steps out of eight. Try five if the pose drifts.")
    html = html.replace("{{brush}}",
        "The eyewear check and brush work in this version too." if live else
        "Use <strong>Take Two</strong> for the eyewear check and brush.")
    if live:
        link=('<p><a href="findings.html#shade">Compare Shade with Light</a> when a face looks '
              'too evenly lit. For a specific change, try <strong>manual</strong> with '
              '<strong>Keep General Edit after photo release</strong> on.</p>') + link
    camera = ""
    if all('"key":"' + key + '"' in chapters for key in ("cameras", "landing2")):
        camera = ('<p>The <a href="findings.html#cameras">phone adapter</a> sometimes moved her arm. '
                  'A <a href="findings.html#landing2">sentence about visitors</a> brought people '
                  'onto an empty landing. Check the first caption before adjusting the face.</p>')
    if '"key":"friend"' in chapters:
        camera += ('<p>Specifying <a href="findings.html#friend">who stood behind the camera</a> '
                   'can put them in the picture. The sunset test repeated the same hat and shirt '
                   'on a second woman in two takes at one seed.</p>')
    if all('"key":"' + key + '"' in chapters for key in ("angletest","exposure")):
        camera += ('<h3>One face, two angles</h3><p>Compared with a second copy of the front '
                   'portrait, a <a href="findings.html#angletest">three-quarter view</a> improved '
                   'the median likeness score on all six tries. At sunset the smile faded both times. '
                   'A <a href="findings.html#exposure">darker portrait</a> barely changed the shade.</p>')
    html = html.replace("{{camera}}", camera)
    html = html.replace("{{proof}}",link)
    compare=""
    if '"key":"compare"' in chapters:
        compare='<a href="findings.html#compare">Compare 017 and Take Two ↗</a>'
    html=html.replace("{{compare}}",compare)
    impression = f'<a href="impressions.html">Rate {review} photos</a>' if review else ''
    details = root / "details.html"
    if (details.is_file() and not details.is_symlink() and
            'content="alexlab-context"' in details.read_text()):
        impression += '<a href="details.html">Phone or generated?</a>'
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
