"""Exercise One Take installation safety without fetching or importing plugins."""
import io
import json
from pathlib import Path
import tempfile
import tarfile
import unittest
from unittest.mock import patch

import setup_one as one
from setup_lock import node_files


class Restore(unittest.TestCase):
    def test_includes_all_local_modules_and_web(self):
        items=one.local()
        base=Path("custom_nodes/as_inf_scene_lock")
        filenames=node_files(one.REPO/base)
        for k in ("brief","depth","handoff","colour_noise","odds","texture","__init__"):
            self.assertIn(k+".py",filenames)
        self.assertIn(base/"handoff.py",items)
        self.assertIn(Path("custom_nodes/as_inf_optional_reference/web/js/loadImageCrop3x4.js"),items)
        self.assertIn(Path("user/default/workflows/alex-one-take.json"),items)
        plain=one.local(False)
        graph=json.loads(plain[Path("user/default/workflows/alex-one-take-plain.json")])
        self.assertNotIn("Image Comparer (rgthree)",[n["type"] for n in graph["nodes"]])
        self.assertEqual(len(set(one.MODEL_KEYS)),8)
        self.assertTrue(all(k in one.TABLE for k in one.MODEL_KEYS))

    def test_existing_diff_and_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            keep=root/"file"
            keep.write_bytes(b"old")
            (root/"link").symlink_to(keep)
            one.verify_files(root,{Path("file"):b"old"})
            with self.assertRaises(FileExistsError):
                one.verify_files(root,{Path("file"):b"new"})
            for bad in (Path("link"),Path("../escape"),keep):
                with self.assertRaises(ValueError):
                    one.target(root,bad)
            with self.assertRaises(FileNotFoundError):
                one.verify_files(root,{Path("missing"):b"x"},True)
            self.assertEqual(keep.read_bytes(),b"old")

    def test_archive_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"plugin.tar.gz"
            def write(names):
                with tarfile.open(path,"w:gz") as f:
                    for key,data in names:
                        entry=tarfile.TarInfo("Example-123/"+key)
                        entry.size=len(data)
                        f.addfile(entry,io.BytesIO(data))
            payload={"__init__.py":b"test\n"}
            with patch.dict(one.PACKAGES,{"plugin":("user/Example","123",one.signature(payload))}):
                write([*payload.items(),("example/demo.py",b"ignored")])
                self.assertEqual(one.unpack("plugin",path),payload)
                write([("__init__.py",b"unexpected")])
                with self.assertRaises(ValueError):
                    one.unpack("plugin",path)
                write([*payload.items(),("../escape",b"ignored")])
                with self.assertRaises(ValueError):
                    one.unpack("plugin",path)
                write([*payload.items(),*payload.items()])
                with self.assertRaises(ValueError):
                    one.unpack("plugin",path)

    def test_local_conflict_precedes_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"custom_nodes").mkdir()
            (root/"main.py").touch()
            (root/"input").mkdir()
            existing=root/"input"/one.PORTRAIT
            existing.write_bytes(b"user supplied")
            with patch.object(one,"external") as network:
                with self.assertRaises(FileExistsError):
                    one.setup(root)
                network.assert_not_called()
            self.assertEqual(existing.read_bytes(),b"user supplied")
