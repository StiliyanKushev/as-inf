from pathlib import Path
import tempfile
import unittest

import numpy as np
from check_plaza import index, replay


class CheckPlaza(unittest.TestCase):
    def test_exact_or_near_replay(self):
        image = np.zeros((4,5,3), np.uint8)
        altered = image.copy()
        altered[1,2,1] = 60
        self.assertEqual(replay(image, image.copy()), dict(control_exact=True,
                         control_mean=0., control_over32=0.))
        self.assertEqual(replay(image, altered), dict(control_exact=False,
                         control_mean=1., control_over32=5.))

    def test_reject_incomplete_or_duplicate_reports(self):
        with tempfile.TemporaryDirectory() as name:
            path = Path(name)/"measure.csv"
            key = "plaza-123-case"
            hdr = "stage,seed,case,variant,estimator\n"
            a = "scene,123,plaza-123-case,case,full\n"
            b = a.replace("full", "heavy")
            path.write_text(hdr+a+b+a.replace("scene","post"))
            self.assertEqual(len(index(path,[key],"estimator")), 2)
            for bad in (a, a+b+b, a.replace("123,","124,",1)+b, a.replace(",case,",",test,")+b):
                path.write_text(hdr+bad)
                with self.assertRaises(ValueError):
                    index(path,[key],"estimator")
