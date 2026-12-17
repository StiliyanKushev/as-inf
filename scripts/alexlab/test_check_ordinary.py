import unittest

import numpy as np

from check_ordinary import direction,cheeks,verticals


class OrdinaryChecks(unittest.TestCase):
    def test_vertical_direction(self):
        for lean in (0,-1,1):
            lines=[(x+10*lean,0,x,100) for x in (20,40,120)]
            lines.extend([(1,1,710,10),(12,4,126,150)])
            value,n=direction(lines,225)
            self.assertEqual(n,3)
            self.assertAlmostEqual(value,5.71*lean)
        self.assertEqual(direction(lines[:2],225),(None,2))
        self.assertEqual(verticals(np.zeros((400,320,3),np.uint8)),(None,0))

    def test_cheeks_and_profile(self):
        img=np.full((120,100,3),195,np.uint8)
        img[:,50:]=55
        face=[10,20,80,80,70,42,30,42,50,59]
        marks=cheeks(img,face)
        self.assertLess(marks["left_x"],50)
        self.assertGreater(marks["right_x"],50)
        self.assertGreater(marks["left_minus_right"],50)
        face[8]=30
        self.assertEqual(cheeks(img,face),{})
