import math
import struct
import unittest

from phone_roll import acceleration, inclination


def note(endian=">",offset=32,tag=8,data=(-1,50,98,100,-1,5)):
    return (b"Apple iOS\x00\x00\x01"+(b"MM" if endian==">" else b"II")+
            struct.pack(endian+"HHHIIi6i",1,tag,10,3,offset,0,*data))


class PhoneRoll(unittest.TestCase):
    def test_signed_rationals(self):
        for endian in "<>":
            self.assertEqual(acceleration(note(endian)),(-.02,.98,-.2))

    def test_skip_missing_or_malformed(self):
        for b in (b"",note()[:-2],note(offset=12),note(offset=72),note(tag=7),
                  note(data=(5,0,1,1,1,1)),note().replace(b"MM",b"AB")):
            self.assertIsNone(acceleration(b))

    def test_reject_weak_evidence(self):
        for value in ((0,0,1),(1,1,1),(.2,0,.2),(float("nan"),1.,0.)):
            self.assertIsNone(inclination(*value))

    def test_orientation_independent(self):
        for deg in (0,1,5,16):
            a=math.cos(math.radians(deg))
            b=math.sin(math.radians(deg))
            for x,y in ((a,b),(b,a),(-b,a),(a,-b),(-a,-b)):
                self.assertAlmostEqual(inclination(x,y,0),deg)
