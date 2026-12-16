from pathlib import Path
import tempfile
import unittest

from likeness import WINDOW, experiments, pairs, views, write_likeness


def fixture():
    rows = {}
    for _,scene,seed,a,b in experiments():
        for batch,variant,step in (a,b):
            r=rows.setdefault((batch,variant,scene,seed),dict(
                batch=batch,variant=variant,scene=scene,seed=seed,outputs={},digests={}))
            r["outputs"][step]=f"{batch}/{scene}-{seed}-{variant}/{step}.png"
            r["digests"][step]="sha-"+r["outputs"][step]
    return list(rows.values())


class Likeness(unittest.TestCase):
    def test_stable_and_balanced(self):
        rows=fixture()
        deck=pairs(rows)
        self.assertEqual(len(deck),198)
        self.assertEqual(len({p["id"] for p in deck}),198)
        self.assertEqual(deck,pairs(reversed(rows)))
        some=pairs([r for r in rows if r["scene"]!="stairs"])
        self.assertEqual(some,[p for p in deck if p["scene"]!="stairs"])
        six=deck[:6]
        self.assertEqual({p["scene"] for p in six},set(WINDOW))
        self.assertEqual(sum(f["stage"]=="off" or f["variant"].endswith("_off")
                             for f in [p["frames"][0] for p in six]),3)
        for p in deck:
            self.assertEqual(p["crop"],WINDOW[p["scene"]])
            for o in p["frames"]:
                self.assertIn(f"{p['scene']}-{p['seed']}-",o["file"])
                self.assertIn(o["stage"],("post","off"))

    def test_missing_and_changed_images_do_not_inherit_choices(self):
        rows=fixture()
        before=[p["id"] for p in pairs(rows)]
        row=next(r for r in rows if r["batch"]=="WP" and r["scene"]=="leaves")
        row["digests"]["post"]="different"
        after=[p["id"] for p in pairs(rows)]
        self.assertNotEqual(before[0],after[0])
        self.assertEqual(before[1:],after[1:])
        del row["outputs"]["post"]
        self.assertEqual([p["id"] for p in pairs(rows)],after[1:])
        with self.assertRaises(ValueError):
            pairs(rows*2)

    def test_no_copy_when_unrelated_and_reject_redirect(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            self.assertEqual(write_likeness(root,[]),0)
            self.assertEqual(list(root.iterdir()),[])
            (root/"review-persona").symlink_to(root)
            with self.assertRaises(FileExistsError):
                views(root)
            (root/"review-persona").unlink()
            (root/"review-persona").mkdir()
            (root/"review-persona"/"persona_front_neutral.png").write_bytes(b"keep")
            with self.assertRaises(ValueError):
                views(root)
            out=root/"likeness.html"
            out.write_text("Personal page")
            with self.assertRaises(FileExistsError):
                write_likeness(root,fixture())
            self.assertEqual(out.read_text(),"Personal page")
