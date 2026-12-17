"""Private UI comparison includes complete, matching exports only."""
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image, PngImagePlugin

from briefing import SEEDS, TAKES, browser_examples
from runner import sha


def export(root, name, release, *, crop=0, seed=SEEDS[0], steps=5, request=""):
    graph = {key: {"inputs": {field: value}} for key, field, value in (
        ("202", "request", request), ("204", "value", seed),
        ("203", "reference_steps", steps), ("739", "earlier_by", release),
        ("69", "denoise", .15))}
    meta = PngImagePlugin.PngInfo()
    meta.add_text("prompt", json.dumps(graph))
    data = {"name": name, "files": {}}
    for key in ("crop", "scene", "portrait", "light"):
        path = root / f"{name}-{key}.png"
        size = (1024, 1280) if key in ("crop", "scene") else (1080, 1350)
        with Image.new("L", size, color=crop if key == "crop" else 0) as im:
            im.save(path, pnginfo=meta)
        data["files"][key] = sha(path)
    (root / f"{name}.json").write_text(json.dumps(data))


class CompareReplays(unittest.TestCase):
    def test_require_the_whole_set_and_identical_crops(self):
        with tempfile.TemporaryDirectory() as name:
            path = Path(name)
            folder = path / "take-two"
            folder.mkdir()
            (path / "take-two.html").touch()
            for _, first, second in TAKES:
                export(folder, first, 0)
                self.assertEqual(browser_examples(path), [])
                export(folder, second, 2)
            records = browser_examples(path)
            self.assertEqual(len(records), 6)
            self.assertEqual([x["variant"] for x in records], ["normal", "marked"] * 3)
            self.assertEqual(records[0]["outputs"]["light"], "take-two/beach-light.png")
            export(folder, "bar", 2, crop=1)
            with self.assertRaisesRegex(ValueError, "crops differ"):
                browser_examples(path)
            for changed in (dict(steps=4), dict(seed=101), dict(request="no glasses")):
                export(folder, "bar", 2, **changed)
                with self.assertRaisesRegex(ValueError, "settings"):
                    browser_examples(path)
            export(folder, "bar", 0)
            with self.assertRaisesRegex(ValueError, "settings"):
                browser_examples(path)
            export(folder, "bar", 2)
            frame = folder / "bar-light.png"
            frame.write_bytes(b"corrupt")
            with self.assertRaisesRegex(ValueError, "browser PNG"):
                browser_examples(path)
            frame.unlink()
            frame.symlink_to(folder / "beach-light.png")
            with self.assertRaisesRegex(ValueError, "browser PNG"):
                browser_examples(path)
