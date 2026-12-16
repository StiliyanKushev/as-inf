"""Do not compare different seeds, sampler layouts or portrait targets."""
import unittest
try:
    import numpy as np
    from camera_change import reference, changes, jobs
except ImportError:
    reference=None


@unittest.skipIf(reference is None,"Needs NumPy and OpenCV")
class CameraTests(unittest.TestCase):
    def test_compare_like_sampler_layouts(self):
        for batch in ("OX","OP"):
            self.assertEqual(reference(batch,31102025,"twist"),
                             ("OP","bakery-31102025-twist_text"))
        for batch in ("OC","OI","OS"):
            self.assertEqual(reference(batch,13042024,"ceiling"),
                             ("OT","bakery-13042024-selfie_ceiling"))
        for batch in ("OQ","OY","OJ"):
            self.assertEqual(reference(batch,13042024,"ceiling"),
                             ("OQ","bakery-13042024-ceiling_plain"))
        with self.assertRaises(ValueError):
            reference("OC",1,"ceiling")
        with self.assertRaises(ValueError):
            reference("OS",27012026,"plain")
        with self.assertRaises(ValueError):
            jobs(None,None,"RX")

    def test_held_out_gain_and_control_change_are_different(self):
        x,y=np.eye(2)
        references=[x]*4+[y]*2
        self.assertEqual(changes(x,x,references),dict(
            control_to_alex=1.,trial_to_alex=1.,gain=0.,trial_to_control=1.))
        self.assertEqual(changes(x,y,references),dict(
            control_to_alex=1.,trial_to_alex=0.,gain=-1.,trial_to_control=0.))
        self.assertRaises(ValueError,changes,x,y,[x]*5)
