"""Never identify a scene-only control or use an unreviewed face score."""
from pathlib import Path
import tempfile
import unittest

try:
    import portrait_order as p
except ImportError:
    p=None


@unittest.skipIf(p is None,"Needs OpenCV and NumPy")
class Ordering(unittest.TestCase):
    def test_require_manual_labels(self):
        for batch in p.BATCHES:
            with tempfile.TemporaryDirectory() as temp:
                src=Path(temp)/"labels.csv"
                rows=["case,appearance"]
                for case in sorted(p.cases(batch)):
                    control=case.split("-",2)[-1] in ("photo","no_photo","repeat","scene",
                                                      "ceiling_text","twist_text","ceiling_bare",
                                                      "ceiling_plain","twist_plain",
                                                      "twist_bare","ceiling_patch","twist_patch")
                    if batch=="UE" and case.split("-",2)[-1] in ("colour","half","break3"):
                        control=True
                    if batch in ("WA","WB") and case.endswith(("-text4","-text5")):
                        control=True
                    rows.append(case+(",control" if control else ",uncertain"))
                src.write_text("\n".join(rows))
                self.assertEqual(len(p.labels(batch,src)),18)
                for bad in [rows[:-1],rows+[rows[-1]],
                            [x.replace(",uncertain",",") for x in rows],
                            [x.replace(",uncertain",",control") for x in rows]]:
                    src.write_text("\n".join(bad))
                    with self.assertRaises(ValueError):
                        p.labels(batch,src)
                if batch in ("WA","WB"):
                    self.assertEqual(sum(r.endswith(",control") for r in rows),6)
                elif batch in ("LD","VX","VY","RY","XA","OP","OI","OQ","UE"):
                    self.assertEqual(sum(r.endswith(",control") for r in rows),
                                     {"OI":12,"OP":6,"XA":6,"OQ":6,"UE":12}.get(batch,3))
                    src.write_text("\n".join(rows).replace(",control",",single"))
                    with self.assertRaises(ValueError):
                        p.labels(batch,src)
                else:
                    self.assertFalse(any(r.endswith(",control") for r in rows))
                if batch in p.STRESS and "boarding" in p.scenes(batch):
                    src.write_text("\n".join(x.replace(",uncertain",",single")
                                    if x.startswith("boarding-") else x for x in rows))
                    with self.assertRaises(ValueError):
                        p.labels(batch,src)
        with self.assertRaises(ValueError):
            p.cases("UNKNOWN")
