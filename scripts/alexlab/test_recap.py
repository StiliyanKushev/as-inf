from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from recap import resolve, write_recap, checked, LIVE, live_results
from runner import sha
from test_briefing import fixtures


class Recap(unittest.TestCase):
    def test_ui_results_need_the_matching_images_and_both_chapters(self):
        chapters = '{"key":"shade"},{"key":"tail"}'
        with tempfile.TemporaryDirectory() as name:
            path = Path(name)
            self.assertFalse(live_results(path, chapters))
            folder = path / "shade"
            folder.mkdir()
            files = {k: folder / (k + ".png") for k in LIVE}
            for k, image in files.items():
                image.write_text(k)
            self.assertFalse(live_results(path, chapters))
            with patch.dict(LIVE, {k: sha(i) for k, i in files.items()}):
                self.assertFalse(live_results(path, '{"key":"shade"}'))
                html = live_results(path, chapters)
                self.assertNotIn("{{", html)
                self.assertEqual(html.count('<img '), 6)
                for k in files:
                    self.assertIn(f'href="shade/{k}.png"', html)
                files["follow-light"].write_text("different rerun")
                self.assertFalse(live_results(path, chapters))

    def test_require_all_inputs_and_evidence(self):
        data = fixtures()
        sample = dict(batch="LSG", scene="sunset", variant="rolloff", seed=27012026,
                      outputs={"post": "example.png"}, digests={"post": "abc"})
        # The crossing post and the rolloff are unique to the overview in some inventories.
        for record in (sample, dict(sample, batch="TV", scene="crossing", variant="quarter", seed=706201)):
            matches = [r for r in data if tuple(r[k] for k in ("batch","scene","seed","variant")) ==
                       tuple(record[k] for k in ("batch","scene","seed","variant"))]
            if matches:
                matches[0]["outputs"].update(record["outputs"])
                matches[0]["digests"].update(record["digests"])
            else:
                data.append(record)
        found = resolve(data)
        self.assertEqual(len(found), 17)
        self.assertEqual(found["target"][1], "GZ/bookshop/162/full/scene.png")
        self.assertEqual(found["dress"][1], "MI/beach/27012026/instruction/scene.png")
        self.assertFalse(resolve([r for r in data if r["batch"] != "GB"]))
        self.assertEqual(found["present"][1], "MGL/plaza/27012026/visitors_watch_on/post.png")
        self.assertFalse(resolve([r for r in data if r["batch"] != "TV"]))
        self.assertFalse(resolve([r for r in data if r["batch"] != "MHR"]))

    def test_files_checked_and_report_private(self):
        with tempfile.TemporaryDirectory() as name:
            path = Path(name)
            image = path / "review-persona" / "persona_front_neutral.png"
            image.parent.mkdir()
            image.write_bytes(b"fixture")
            view = image.relative_to(path).as_posix()
            sample = {k: ("<title>", view, sha(image)) for k in (
                "portrait","crossing","noz","light","old","source","five","release",
                "missing","present","sunlit","shade","try","profile","direct","target","dress")}
            self.assertFalse(write_recap(path, []))
            with patch("recap.resolve", return_value=sample):
                self.assertTrue(write_recap(path, []))
                dst = path / "start.html"
                html = dst.read_text()
                self.assertIn("&lt;title&gt;", html)
                self.assertNotIn("{{",html)
                self.assertNotIn("library/index.html", html)
                self.assertNotIn(str(path), html)
                self.assertNotIn("findings.html#compare", html)
                self.assertIn("Start with Alex Light.", html)
                self.assertNotIn("findings.html#cameras", html)
                self.assertNotIn('href="details.html"',html)
                (path / "details.html").write_text('content="alexlab-context"')
                (path / "findings.html").write_text('{"key":"compare"}')
                self.assertTrue(write_recap(path, []))
                self.assertIn("findings.html#compare", dst.read_text())
                self.assertIn('href="details.html"', dst.read_text())
                (path / "findings.html").write_text('[{"key":"landing2"},{"key":"cameras"}]')
                with patch("recap.live_results", return_value="<div id='live'></div>"):
                    self.assertTrue(write_recap(path, []))
                html = dst.read_text()
                self.assertIn("Start with Alex Shade.", html)
                self.assertIn("five steps out of eight", html)
                self.assertIn("findings.html#cameras", html)
                self.assertIn("findings.html#landing2", html)
                self.assertNotIn("{{",html)
                dst.write_text("owner's report")
                with self.assertRaises(FileExistsError):
                    write_recap(path, [])
                self.assertEqual(dst.read_text(), "owner's report")
            for bad in (str(image), "../outside.png", "review-persona/../start.html"):
                with self.assertRaises(ValueError):
                    checked(path, bad, sha(image))
            with self.assertRaises(ValueError):
                checked(path, view, "bad digest")
