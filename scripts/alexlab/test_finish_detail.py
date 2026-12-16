from unittest import TestCase
import numpy as np
from finish_detail import bands, common, stats


class Paired(TestCase):
    def test_scales(self):
        image=np.random.default_rng(42).normal(size=(192,144)).astype(np.float32)
        active=np.zeros_like(image,dtype=bool)
        active[18:-16,24:-26]=True
        separated=bands(image,active)
        np.testing.assert_allclose(sum(separated.values()),image[active],rtol=3e-6,atol=5e-7)
        for values in separated.values():
            r=stats(values,values)
            self.assertEqual(r["mae"],0.)
            self.assertAlmostEqual(r["sd_ratio"],1.)
            self.assertAlmostEqual(r["corr"],1.)
        with self.assertRaises(ValueError):
            bands(image,np.zeros_like(active))

    def test_intersection(self):
        a=np.ones((480,360),np.uint8)
        b=a.copy()
        a[160:190,160:215]=6
        b[195:215,160:212]=3
        b[219:259,189:201]=10
        m=common([a,b],(101,102,174,208),6)
        self.assertTrue(m[116,141])
        self.assertFalse(m[191,100])
        self.assertFalse(m[154,158])
        self.assertFalse(m[220,195])
        self.assertTrue(m[236,192])
        with self.assertRaises(ValueError):
            common([a,b],(101,102,174,208),0)
