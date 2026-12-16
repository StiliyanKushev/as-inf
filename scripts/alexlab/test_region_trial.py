from copy import deepcopy
import unittest

from experiment import SCENES
from one_take import graph
from region_trial import OPTIONS, DIMS, fork, rects
from runner import stage_graph


class Branches(unittest.TestCase):
    def test_cells(self):
        for scene in SCENES:
            for head in (False,True):
                masks=[]
                for margin in (0,5):
                    cells=set()
                    for x,y,w,h in rects(scene,head,margin):
                        self.assertTrue(0<=x<x+w<=DIMS[0])
                        self.assertTrue(0<=y<y+h<=DIMS[1])
                        cells.update((i,j) for i in range(x,x+w) for j in range(y,y+h))
                    masks.append(cells)
                self.assertTrue(set()<masks[0]<masks[1])
                self.assertLess(len(masks[1]),.5*DIMS[0]*DIMS[1])
        for bad in (-1,11,0.,False):
            with self.assertRaises(ValueError):
                list(rects("stairs",True,bad))

    def test_mask_paths(self):
        for s in SCENES:
            g=graph(image=SCENES[s])
            backup=deepcopy(g)
            for suite,labels in OPTIONS.items():
                self.assertEqual(len(set(labels)),6)
                for label in labels:
                    z=fork(g,s,suite,label)
                    self.assertEqual(g,backup)
                    z,_=stage_graph(z,"study/test",{"scene":["60",0]})
                    def read(k):
                        return z[k]["inputs"]
                    self.assertEqual(read("36")["latent_image"],["184",0])
                    self.assertEqual(read("184")["destination"],["721",0])
                    self.assertEqual(read("184")["source"],["181",0])
                    self.assertEqual(read("3")["reference_steps"],3)
                    self.assertEqual(read("36")["start_at_step"],["3",0])
                    self.assertEqual(sum(row["class_type"]=="VAEDecode" for row in z.values()),1)
                    self.assertEqual(read("721")["latent_image"],read("181")["latent_image"])
                    self.assertEqual(read("721")["start_at_step"],read("181")["start_at_step"])
                    if label=="delay" or suite=="face":
                        self.assertEqual(read("180")["end_at_step"],2 if suite=="face" else 1)
                        self.assertEqual(read("180")["add_noise"],"enable")
                        self.assertEqual(read("721")["latent_image"],["180",0])
                        self.assertEqual(read("181")["add_noise"],"disable")
                        self.assertEqual(read("721")["add_noise"],"disable")
                    else:
                        self.assertEqual(read("181")["latent_image"],["15",0])
                        self.assertEqual(read("181")["add_noise"],"enable")
                        self.assertEqual(read("721")["add_noise"],"enable")
                    self.assertEqual(read("181")["return_with_leftover_noise"],"enable")
                    self.assertEqual(read("181")["noise_seed"],read("721")["noise_seed"])
                    self.assertEqual(read("181")["model"],["43" if suite=="face" else "19",0])
                    self.assertEqual(read("34")["prompt"],["182" if suite=="change" else "2",1])
                    if suite!="face":
                        self.assertEqual(read("183")["grounding_px"],256)
                        self.assertEqual(read("183")["prompt"],["182",0])
                    self.assertEqual(read("2")["request"],"")
                    self.assertEqual(read("159")["value"],dict(zero=0,all=1,half=.5,reverse=1).get(label,0))
                    if label not in ("all","zero","half"):
                        self.assertEqual(read("161")["operation"],"subtract" if label=="reverse" else "add")
        for a,b in (("face","delay"),("missing","all"),("keep","reverse")):
            with self.assertRaises(ValueError):
                fork(g,"stairs",a,b)

    def test_incompatible_setup(self):
        for key,value in (("size","1024 × 1280"),("reference_steps",4)):
            g=graph(image=SCENES["stairs"])
            g["3"]["inputs"][key]=value
            with self.assertRaises(ValueError):
                fork(g,"stairs","face","all")


if __name__=="__main__":
    unittest.main()
