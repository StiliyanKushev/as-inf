import copy
from pathlib import Path
import unittest

from expression_mix import GESTURE, SCALES, WORDS, guidance
from finish_cues import BASE, graph
from finish_words import STAGES
from runner import stage_graph


class Mixture(unittest.TestCase):
    def setUp(self):
        self.text=BASE+" Keep her gentle smile."
        self.g=graph("sunset",Path("shot.png"),self.text,27012026)

    def test_matched_reference_paths(self):
        original=copy.deepcopy(self.g)
        for k,weight in SCALES.items():
            mixed=guidance(self.g,k)
            api,_=stage_graph(mixed,"dry",STAGES,["321"])
            self.assertEqual(api["34"]["inputs"],dict(model=["10",0],cond1=["873",0],
                             cond2=["108",0],negative=["109",0],cfg_conds=weight,
                             cfg_cond2_negative=1.,style="regular"))
            self.assertEqual(api["871"]["inputs"]["text"],self.text+" "+GESTURE["sunset"])
            for a,b in (("872","103"),("873","108")):
                self.assertEqual(api[a]["inputs"]["latent"],api[b]["inputs"]["latent"])
            self.assertEqual({i:v for i,v in mixed.items() if i in original and i!="34"},
                             {i:v for i,v in original.items() if i!="34"})
            self.assertEqual(original,self.g)

    def test_single_conditions(self):
        for k,words in WORDS.items():
            edited=guidance(self.g,k)
            self.assertEqual(edited["232"]["inputs"]["value"],self.text+" "+words)
            self.assertEqual(edited["34"],self.g["34"])
            self.assertEqual(set(edited),set(self.g))

    def test_reject_unknown_or_mismatched_prompts(self):
        with self.assertRaises(ValueError):
            guidance(self.g,"unknown")
        self.g["232"]["inputs"]["value"]=BASE
        with self.assertRaises(ValueError):
            guidance(self.g,"all")
        self.g["34"]["inputs"]["cfg"]=2
        with self.assertRaises(ValueError):
            guidance(self.g,"half")
