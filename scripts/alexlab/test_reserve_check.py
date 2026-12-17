import unittest

import numpy as np
from reserve_check import compare


class ReserveCheck(unittest.TestCase):
    def test_best_and_median_can_disagree(self):
        a=np.array([.80,.70,.60,.50,.40,.30])
        b=np.array([.75,.85,.55,.42,.35,.27])
        r=compare(a,b)
        self.assertAlmostEqual(r["nearest"],.05)
        self.assertAlmostEqual(r["same_best"],-.05)
        self.assertLess(r["median"],0.)
        self.assertEqual((r["best_changed"],r["lower"],r["higher"]),(1,5,1))
        self.assertEqual(r["omissions_lower"],sum(
            np.median(np.delete(b,i))<np.median(np.delete(a,i)) for i in range(6)))
        for k in ("mean","median","nearest"):
            self.assertAlmostEqual(compare(b,a)[k],-r[k])

    def test_equal_or_invalid(self):
        a=[.5]*6
        self.assertTrue(all(v==0 for v in compare(a,a).values()))
        self.assertEqual(compare(a,np.zeros(6))["omissions_lower"],6)
        for bad in ([.3]*5,[0]*7, [1.01]*6,[np.nan]*6,[np.inf]*6,[[.2]*6]):
            self.assertRaises(ValueError,compare,a,bad)
