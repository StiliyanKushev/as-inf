import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from context_review import choices, credit, prepare, relative, write
from phone_files import records


class Context(unittest.TestCase):
    def test_plan(self):
        rows = choices()
        self.assertEqual(len(rows),16)
        photos = {i["id"]:i for i in records()+records(check_iso=True)+records(shadows=True)}
        for r in rows:
            data = credit(photos[r["id"]])
            self.assertTrue(data["licence"] and data["author"])
            self.assertTrue(data["terms"].startswith("https://creativecommons.org/"))
            self.assertTrue(r["x"]+192<=960 and r["y"]+192<=1200)
        self.assertRaises(ValueError,credit,dict(photos[rows[0]["id"]],page="https://invalid.org/"))
        self.assertRaises(ValueError,credit,dict(photos[rows[0]["id"]],license_url="javascript:1"))

    def test_missing_and_changed_inputs(self):
        a=choices()[0]
        with tempfile.TemporaryDirectory() as name:
            path=Path(name)
            with self.assertRaises(ValueError):
                prepare(path)
            case=f'{a["scene"]}-{a["seed"]}-{a["variant"]}'
            dest=path/a["batch"]/case
            dest.mkdir(parents=True)
            pic=dest/"post_00001_.png"
            pic.write_bytes(b"bad")
            row=dict(status="success",case=case,params=a,
                     files=dict(post=dict(file=pic.name,sha256=a["digest"])))
            (dest/"result.json").write_text(json.dumps(row))
            self.assertRaisesRegex(ValueError,"Changed post",prepare,path)
            link=dest/"other.png"
            link.symlink_to(pic)
            self.assertRaises(ValueError,relative,path,link)
            self.assertRaises(ValueError,relative,dest,Path(__file__).resolve())
            self.assertEqual(relative(dest,pic),pic.name)

    def test_does_not_replace_owner_page_or_interpolate_markup(self):
        with tempfile.TemporaryDirectory() as name,patch("context_review.prepare",return_value=[dict(title="</script>")]):
            root=Path(name)
            page=write(root)
            html=page.read_text()
            self.assertNotIn("/*CARDS*/[]",html)
            self.assertNotIn('"</script>"',html)
            self.assertIn('content="alexlab-context"',html)
            self.assertEqual(page,write(root))
            page.write_text("owner")
            self.assertRaises(FileExistsError,write,root)
            self.assertEqual(page.read_text(),"owner")
