"""Source and UI evidence for the private four-output tour."""
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image, PngImagePlugin
import numpy as np

from check_shade_posts import difference, shadow
from runner import sha
from shade_gallery import POSTS, VIEWS, evidence, shade_examples

SEED = 27012026


def write(folder, name, *, crop=0, step=5, other=0, tint=0):
    plaza = name in ("edit", "follow")
    inputs = {
        "204": {"value": SEED}, "203": {"reference_steps": step},
        "739": {"earlier_by": 2 if name in ("marked", "empty") else 0},
        "202": {"mode": "manual" if plaza else "new take",
                "request": "Remove only her sunglasses." if plaza else "Bakery" if name == "empty" else ""},
        "69": {"denoise": .15}, "751": {"value": name == "edit"},
        "753": {"method": "rolloff", "amount": 0. if name == "empty" else .8, "fraction": .1},
        "23": {"hidden": other},
    }
    meta = PngImagePlugin.PngInfo()
    meta.add_text("prompt", json.dumps({k: {"inputs": v} for k, v in inputs.items()}))
    proof = dict(name=name, last_edit=name == "edit", files={},
                 status="Off" if name == "empty" else "Unchanged. Guard")
    for key in POSTS if name in ("empty", "take") else (*POSTS, "crop"):
        path = folder / f"{name}-{key}.png"
        size = (1024, 1280) if key in ("scene", "crop") else (1080, 1350)
        with Image.new("L", size, crop if key == "crop" else tint if key == "shade" else 0) as im:
            im.save(path, pnginfo=meta)
        proof["files"][key] = sha(path)
    (folder / f"{name}.json").write_text(json.dumps(proof))


class ShadeGallery(unittest.TestCase):
    def test_pixel_extents_and_guarded_patch(self):
        a = np.full((32, 16, 3), 59, np.uint8)
        b = a.copy()
        b[4:11, 6:10] = 0
        b[4, 6] = 51
        d = difference(a, b)
        self.assertEqual([d[k] for k in ("x", "y", "w", "h")], [6, 4, 4, 7])
        self.assertEqual([d[k] for k in ("changed", "over32", "dark_0")], [28, 27, 27])
        self.assertEqual(difference(a, a)["w"], 0)
        with self.assertRaisesRegex(ValueError, "shoulder"):
            shadow({"scene": a}, None, {})

    def test_matched_pair(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            folder = root / "shade"
            folder.mkdir()
            for _, name in VIEWS[:-1]:
                write(folder, name)
            self.assertEqual(shade_examples(root, SEED), [])
            write(folder, VIEWS[-1][1])
            rows = shade_examples(root, SEED)
            self.assertEqual(len(rows), len(VIEWS))
            self.assertEqual(rows[1]["outputs"]["shade"], "shade/edit-shade.png")
            self.assertNotIn("crop", rows[-1]["outputs"])
            for kw, error in ((dict(crop=20), "crops"), (dict(other=10), "Unmatched"),
                              (dict(step=4), "settings"), (dict(tint=1), "bypass")):
                write(folder, "edit", **kw)
                with self.assertRaisesRegex(ValueError, error):
                    shade_examples(root, SEED)

    def test_tampered_capture(self):
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            write(folder, "follow")
            p = folder / "follow-shade.png"
            p.write_bytes(b"bad")
            with self.assertRaisesRegex(ValueError, "PNG"):
                evidence(folder, "follow", SEED)
            p.unlink()
            p.symlink_to(folder / "follow-light.png")
            with self.assertRaisesRegex(ValueError, "PNG"):
                evidence(folder, "follow", SEED)
