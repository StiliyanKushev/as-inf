"""Audit missing measurements, pairing and interpretation of the seed screen."""
import unittest
from unittest.mock import patch

import scene_pairs as sp


def example():
    return dict(full={"scene":"beach","status":"ok","median":"0.5",
                      "left_wrist":"0","worst":"left_elbow","left_elbow":"3"},
                heavy={"status":"skipped"},base={},face={"status":"lost"},
                eye={"status":"ok","resnet18_v2":".041","segformer_b0":".06"},
                tile={},edges={},block={})


class Pairing(unittest.TestCase):
    def test_keep_unknowns(self):
        src=example()
        data=sp.summary(src)
        self.assertEqual((data["wrist"],data["wrists"],data["max_joint"]),(0.,1,3.))
        for k in ("heavy","abs_L","same_tiles","smile","scale"):
            self.assertIsNone(data[k],k)
        src["full"]["right_wrist"]="4.3"
        self.assertEqual(sp.summary(src)["wrist"],4.3)
        src["full"]["left_wrist"]="NaN"
        with self.assertRaises(ValueError):
            sp.summary(src)

    def test_eyewear_agreement(self):
        src=example()
        self.assertEqual(sp.summary(src)["eyewear"],1)
        src["full"]["scene"]="stairs"
        self.assertEqual(sp.summary(src)["eyewear"],0)
        src["eye"]["segformer_b0"]=".04"
        self.assertIsNone(sp.summary(src)["eyewear"])
        src["eye"]["resnet18_v2"]="0.01"
        self.assertEqual(sp.summary(src)["eyewear"],1)
        src["eye"]["status"]="lost"
        self.assertIsNone(sp.summary(src)["eyewear"])

    def test_deltas_require_same_seed(self):
        data=[dict(sp.summary(example()),scene="beach",seed=n,variant=v,full=metric,
                   eyewear=None if n==2 else 1)
              for i,v in enumerate(("blank","short","joint","blank100","brief100","touch100"))
              for n,metric in ((1,i+1),(2,30-2*i))]
        by_arm=list(sp.group(data))
        self.assertEqual(by_arm[0]["eyewear_n"],1)
        self.assertEqual(by_arm[0]["eyewear"],1)
        self.assertEqual(by_arm[0]["full"],15.5)
        with patch.object(sp,"SCENES",("beach",)),patch.object(sp,"SEEDS",(1,2)):
            changes=list(sp.pairs(data[::-1]))
            self.assertEqual([r["full"] for r in changes],[3,-6,3,-6,1,-2,1,-2])
            self.assertIsNone(changes[1]["eyewear"])
            with self.assertRaises(ValueError):
                list(sp.pairs(data+[data[0]]))
            with self.assertRaises(KeyError):
                list(sp.pairs(data[1:]))

    def test_unique_rows(self):
        row={"batch":"DV","case":"x"}
        with self.assertRaises(ValueError):
            sp.many([row,row])
        self.assertEqual(len(sp.many([row,dict(row,batch="DW")])),2)
