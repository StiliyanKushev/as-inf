import unittest

import numpy as np
from likeness_controls import METHODS, transform, metric


class SensitivityChecks(unittest.TestCase):
    def test_feature_input(self):
        image=np.random.default_rng(1).integers(0,256,(112,112,3),dtype=np.uint8)
        self.assertIs(transform(image,"base"),image)
        for name in METHODS[1:]:
            a=transform(image,name)
            self.assertEqual(a.dtype,image.dtype)
            self.assertEqual(a.shape,image.shape)
            np.testing.assert_array_equal(a[:,:,0],a[:,:,2])
            self.assertEqual(bool("inner" in name),bool(np.all(a[:3,:3]==128)))
        self.assertLess(transform(image,"lowpass").std(),transform(image,"contrast").std())

    def test_invalid(self):
        for shape in ((111,112,3),(112,112),(112,112,4)):
            with self.assertRaises(ValueError):
                transform(np.zeros(shape,dtype=np.uint8),"grey")
        with self.assertRaises(ValueError):
            transform(np.zeros((112,112,3),dtype=np.uint8),"contrast")

    def test_median_per_method(self):
        a=np.array([[1.,0.],[0.,1.]])
        refs=np.stack((a,-a,a))
        np.testing.assert_array_equal(metric(a,refs),[1.,1.])
