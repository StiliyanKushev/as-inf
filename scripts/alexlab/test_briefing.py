from pathlib import Path
import tempfile
import unittest

from briefing import catalogue, collect, write_briefing


def fixtures():
    rows = {}
    for page in catalogue():
        for _, group in page["rows"]:
            for _, key, stage in group:
                batch, scene, seed, variant = key
                row = rows.setdefault(key, dict(batch=batch, scene=scene, seed=int(seed),
                                                 variant=variant, outputs={}, digests={}))
                row["outputs"][stage] = "/".join(key) + "/" + stage + ".png"
                row["digests"][stage] = stage + "_digest"
    return list(rows.values())


class FieldNotes(unittest.TestCase):
    def test_examples_are_paired_and_do_not_mix_stages(self):
        items = fixtures()
        chapters = collect([{"batch": "archive"}, *reversed(items)])
        self.assertEqual([x["key"] for x in chapters],
                         ["near", "compare","shade","visitors","repeatvisit","landing","landing2","friend","remove","tail","changes","survival","neighbour","sunglasses","lenses","contact","fresh","drift","angletest","finish","blank","skin","adapter","repeat","room","hint","gesture","features","smile","light","brim","exposure","take", "camera", "cameras","moment", "street","ordinary", "indoors", "focus", "hair",
                          "depth", "edits", "expression", "decoder", "daylight", "shadow", "ground", "shoes"])
        self.assertEqual([len(x["groups"]) for x in chapters], [3, 6, 7, 3, 3, 6, 6, 6, 6, 6, 6, 3, 4, 8, 6, 9, 3, 6, 12, 3, 3, 3, 3, 3, 3, 6, 6, 9, 6, 3, 6, 6, 3, 6, 12, 6, 6, 12, 6, 12, 6, 3, 3, 9, 9, 6, 1, 2, 9])
        ordinary=next(p for p in chapters if p["key"]=="ordinary")
        for g in ordinary["groups"]:
            self.assertEqual(len({(p["batch"],p["scene"],p["seed"]) for p in g["items"]}),1)
            self.assertEqual({p["stage"] for p in g["items"]},{"post"})
            self.assertEqual(len(g["items"]),3)
        self.assertEqual([r["stage"] for r in chapters[0]["groups"][1]["items"]],
                         ["source", "scene", "post"])
        named={p["key"]:p for p in chapters}
        for i,g in enumerate(named["angletest"]["groups"]):
            self.assertEqual(len({(p["batch"],p["scene"],p["seed"]) for p in g["items"]}),1)
            self.assertEqual([p["variant"] for p in g["items"]],["front","front","smile","angle"]
                             if i%2 else ["front","repeat","second","close"])
            self.assertEqual([p["stage"] for p in g["items"]],["scene" if i%2 else "post"]+["post"]*3)
        for g in named["exposure"]["groups"]:
            self.assertEqual(len({(p["batch"],p["scene"],p["seed"]) for p in g["items"]}),1)
            self.assertEqual([p["stage"] for p in g["items"]],["scene","post","post","post"])
            self.assertEqual([p["variant"] for p in g["items"]],["native","native","half","quarter"])
        for i,g in enumerate(named["friend"]["groups"]):
            self.assertEqual({(p["batch"],p["scene"]) for p in g["items"]},{("KCD","sunset")})
            self.assertEqual(len({p["seed"] for p in g["items"]}),1)
            self.assertEqual([p["variant"] for p in g["items"]],
                             [v+("_without" if i%2 else "_with") for v in ("base","phone16","tail")])
        for i,g in enumerate(named["cameras"]["groups"]):
            self.assertEqual(len({(p["batch"],p["scene"],p["seed"]) for p in g["items"]}),1)
            self.assertEqual({p["stage"] for p in g["items"]},{"scene"})
            self.assertEqual([p["variant"] for p in g["items"]],
                             ["base","phone16","canon","pair"] if i%2 else
                             ["base","phone12","phone16","tail"])
        for i,g in enumerate(named["landing2"]["groups"]):
            self.assertEqual(len({(p["batch"],p["scene"],p["seed"]) for p in g["items"]}),1)
            self.assertEqual([p["variant"] for p in g["items"]],
                             [v+("_without" if i%2 else "_with") for v in ("base","phone16","tail")])
        for g in named["shade"]["groups"]:
            self.assertEqual([p["stage"] for p in g["items"]],["scene","portrait","light","shade"])
            self.assertEqual({p["batch"] for p in g["items"]},{"Shade"})
            self.assertEqual(len({p["variant"] for p in g["items"]}),1)
        for g in named["tail"]["groups"]:
            self.assertEqual([p["batch"] for p in g["items"]],["A","MFX","MFX","MFX"])
            self.assertEqual(len({p["seed"] for p in g["items"][1:]}),1)
        for g in named["remove"]["groups"]:
            self.assertEqual([p["batch"] for p in g["items"]],["A","MIF","MIF","MIF"])
            self.assertEqual(len({p["seed"] for p in g["items"][1:]}),1)
        for i,g in enumerate(named["compare"]["groups"]):
            self.assertEqual(len({p["scene"] for p in g["items"]}),1)
            self.assertEqual({p["seed"] for p in g["items"]},{"27012026"})
            self.assertEqual([p["stage"] for p in g["items"]],
                             ["crop","scene","light","light"] if i%2 else
                             ["crop","post","portrait","light"])
            self.assertEqual(g["items"][-1]["variant"],"marked" if i%2 else "normal")
        for i,g in enumerate(named["contact"]["groups"]):
            self.assertEqual(len({(p["batch"],p["scene"],p["seed"]) for p in g["items"]}),1)
            stages=(["source","scene","scene","scene"],["source","post","post","mask"],["scene"]*4)
            self.assertEqual([p["stage"] for p in g["items"]],stages[i//3])
            self.assertEqual(g["items"][0]["batch"],"GB" if 3<=i<6 else "GZ")
        for g in named["changes"]["groups"]:
            self.assertEqual(len({p["scene"] for p in g["items"]}),1)
            self.assertEqual([p["batch"] for p in g["items"]],["A","MI","MI","MI"])
            self.assertEqual({p["seed"] for p in g["items"]},{"27012026"})
        for g in named["lenses"]["groups"]:
            self.assertEqual({p["batch"] for p in g["items"]},{"EY"})
            self.assertEqual(len({(p["scene"],p["seed"]) for p in g["items"]}),1)
            self.assertEqual([p["variant"] for p in g["items"]],["open","clear","dark"])
        for g in named["landing"]["groups"]:
            self.assertEqual({p["batch"] for p in g["items"]},{"MC"})
            self.assertEqual(len({p["seed"] for p in g["items"]}),1)
            self.assertEqual([p["variant"].split("_")[-1] for p in g["items"]],
                             ["second","moment","quiet"])
        for g in named["sunglasses"]["groups"]:
            first, default, named_pair = g["items"]
            self.assertEqual(first["variant"], default["variant"])
            self.assertEqual(default["variant"][:-3]+"on", named_pair["variant"])
            self.assertEqual({p["stage"] for p in (default, named_pair)}, {"post"})
            self.assertEqual(len({p["seed"] for p in g["items"]}),1)
        for g in named["survival"]["groups"]:
            self.assertEqual([(p["batch"],p["stage"]) for p in g["items"]],
                             [("A","source"),("MHR","post"),("MHR","post")])
        for g in named["neighbour"]["groups"]:
            self.assertEqual({(p["batch"],p["scene"]) for p in g["items"]},{("HB","beach")})
        for g in named["blank"]["groups"]:
            self.assertEqual({p["batch"] for p in g["items"]},{"WZP"})
            self.assertEqual([(p["variant"],p["stage"]) for p in g["items"]],
                             [("word15","off"),("word15","post"),("empty15","post"),("empty10","post")])
        for g in named["visitors"]["groups"]:
            self.assertEqual(len({(p["scene"],p["seed"]) for p in g["items"]}),1)
            self.assertEqual([(p["batch"],p["variant"],p["stage"]) for p in g["items"]],
                             [("A","control","source"),("MR","close","scene"),
                              ("MR","visitors","scene"),("MR","margin","scene")])
        for g in named["features"]["groups"]:
            self.assertEqual(len({(p["batch"],p["scene"],p["seed"]) for p in g["items"]}),1)
            self.assertEqual([p["variant"] for p in g["items"]],["off","all","keep_eyes","keep_middle"])
        for i,g in enumerate(named["smile"]["groups"]):
            self.assertEqual({(p["batch"],p["scene"],p["seed"]) for p in g["items"]},
                             {("WQM","sunset",("27012026","13042024")[i%2])})
            self.assertEqual([p["stage"] if p["stage"]=="scene" else p["variant"] for p in g["items"]],
                             (["scene","zero","quarter","half"],["scene","half","high","all"],
                              ["parted","barely","sliver","relaxed"])[i//2])
        for g in named["gesture"]["groups"]:
            self.assertEqual(len({(p["scene"],p["seed"]) for p in g["items"]}),1)
            self.assertEqual([(p["batch"],p["variant"],p["stage"]) for p in g["items"]],
                             [("WQE","plain","scene"),("WQE","plain","post"),
                              ("WQE","feature","post"),("WQS","together","post")])
        for g in named["brim"]["groups"]:
            self.assertEqual(len({(p["scene"],p["seed"]) for p in g["items"]}),1)
            self.assertEqual([(p["batch"],p["variant"],p["stage"]) for p in g["items"]],
                             [("LS","off","source"),("LS","off","post"),("LS","shared","post"),
                              ("LSF","shared","post")])
        for g in named["skin"]["groups"]:
            self.assertEqual([(p["batch"],p["variant"]) for p in g["items"]],
                             [("HKB","off"),("HKB","fine"),("HKB","detail"),("WL","mild")])
        for g in named["finish"]["groups"]:
            self.assertEqual([(p["variant"],p["stage"]) for p in g["items"]],
                             [("mild","off"),("mild","post"),("old","post")])
        for g in named["adapter"]["groups"]:
            self.assertEqual([p["variant"] for p in g["items"]],
                             ["plain","name","light_name","standard_name"])
        for g in named["room"]["groups"]:
            self.assertEqual({p["stage"] for p in g["items"]},{"scene"})
            self.assertEqual(len({p["seed"] for p in g["items"]}),1)
        for g in named["drift"]["groups"]:
            self.assertEqual([p["stage"] for p in g["items"]],["scene","off","post"])
            self.assertEqual(len({(p["scene"],p["variant"],p["seed"]) for p in g["items"]}),1)
        for g in named["hint"]["groups"]:
            self.assertEqual({p["stage"] for p in g["items"]},{"off"})
            self.assertEqual([p["variant"] for p in g["items"]],["original","one","two"])
        for g in named["fresh"]["groups"]:
            self.assertEqual([p["stage"] for p in g["items"]],["source","scene","post"])
            self.assertEqual(len({(p["scene"],p["variant"],p["seed"]) for p in g["items"]}),1)
            self.assertEqual({p["batch"] for p in g["items"]},{"WJ"})
        self.assertEqual([r["stage"] for r in named["take"]["groups"][1]["items"]],
                         ["source", "scene", "scene"])
        self.assertEqual([g["items"][2]["batch"] for g in named["near"]["groups"]],["J5","SB","JA"])
        self.assertEqual([r["stage"] for r in named["ground"]["groups"][1]["items"]],
                         ["source","post","scene"])
        for g in named["shoes"]["groups"]:
            self.assertEqual([r["stage"] for r in g["items"]],["post","post"])
            self.assertEqual(len({r["seed"] for r in g["items"]}),1)
        for i,group in enumerate(named["expression"]["groups"]):
            self.assertEqual(len(group["items"]),4)
            self.assertEqual({i["seed"] for i in group["items"][1:]},
                             {("900127","900253","900437")[i%3]})
        for group in named["decoder"]["groups"]:
            self.assertEqual([r["sha"] for r in group["items"]],
                             ["scene_digest", "hd_digest", "fix_digest"])
        self.assertEqual(named["edits"]["groups"][2]["items"][2]["path"],
                         "LM/plaza/13042024/small/scene.png")
        for key in ("moment","hair","focus","daylight","indoors","street"):
            for group in named[key]["groups"]:
                self.assertEqual(len({(r["seed"],r["scene"]) for r in group["items"]}),1)
                self.assertEqual({r["stage"] for r in group["items"]},
                                 {"scene" if key in ("moment","indoors","street") else "post"})
        self.assertEqual(named["moment"]["groups"][0]["items"][1]["path"],
                         "OY/bakery/27012026/twist_quarter/scene.png")
        self.assertEqual(named["hair"]["groups"][0]["items"][2]["path"],
                         "BKF/low/900127/texture/post.png")

    def test_omit_incomplete_chapter_only_and_reject_duplicates(self):
        items = fixtures()
        next(row for row in items if row["batch"] == "VD")["outputs"].pop("hd")
        chapters = collect(items)
        self.assertEqual(len(chapters), len(list(catalogue()))-1)
        self.assertNotIn("decoder", [x["key"] for x in chapters])
        with self.assertRaises(ValueError):
            collect([*items, items[0]])

    def test_output_is_private_escapes_paths_and_preserves_user_files(self):
        with tempfile.TemporaryDirectory() as name:
            folder, items = Path(name), fixtures()
            out = folder / "findings.html"
            self.assertEqual(write_briefing(folder, []), 0)
            self.assertFalse(out.exists())
            items[0]["outputs"]["source"] = "</script>12.png"
            self.assertEqual(write_briefing(folder, items), len(list(catalogue())))
            self.assertEqual(out.stat().st_mode & 0o777, 0o600)
            self.assertNotIn("</script>12.png", out.read_text())
            self.assertIn(r"\u003c/script>12.png", out.read_text())
            self.assertEqual(write_briefing(folder, items), len(list(catalogue())))
            out.write_text("Personal notes")
            with self.assertRaises(FileExistsError):
                write_briefing(folder, items)
            self.assertEqual(out.read_text(), "Personal notes")
            out.unlink()
            out.symlink_to(folder / "elsewhere.html")
            with self.assertRaises(FileExistsError):
                write_briefing(folder, items)
            self.assertFalse((folder / "elsewhere.html").exists())
