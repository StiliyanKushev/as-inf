"""First scene and optional local portrait controls."""
import sys
from pathlib import Path
import unittest


class Brief(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
        self.addCleanup(sys.path.pop,0)
        from custom_nodes.as_inf_scene_lock import brief
        self.b=brief

    def test_caption_switch(self):
        p=self.b.TakePrompt()
        self.assertEqual(p.check_lazy_status(False,"new take"),[])
        self.assertEqual(p.check_lazy_status(True,"manual"),[])
        self.assertEqual(p.check_lazy_status(True,"new take"),["caption"])
        self.assertEqual(p.check_lazy_status(True,"new take","view"),[])
        self.assertIn("bakery",p.compose(False,"new take"," ")[0])
        self.assertEqual(p.compose(False,"new take","the beach","ignored"),("the beach",))
        self.assertEqual(p.compose(True,"manual","the beach","ignored"),("the beach",))
        for mode in self.b.MODES[:-1]:
            txt=p.compose(True,mode," ","A red sweater")[0]
            self.assertIn("A red sweater.",txt)
            self.assertEqual(self.b.GROUP in txt,mode=="move visitors")
            self.assertEqual(self.b.CLOSE in txt,mode!="caption only")
            self.assertTrue(p.compose(True,mode,"Blue","A red sweater")[0].endswith("Blue"))
        with self.assertRaises(ValueError):
            p.compose(True,"new take","")

    def test_identity_words(self):
        f=self.b.FinishPrompt()
        self.assertEqual(f.check_lazy_status(True),["caption"])
        self.assertEqual(f.check_lazy_status(True,"glasses"),[])
        self.assertEqual(f.check_lazy_status(False),[])
        self.assertTrue(f.compose(True,"","cap")[0].endswith("cap"))
        self.assertTrue(f.compose(True,"A hat","cap")[0].endswith("A hat"))
        self.assertEqual(f.compose(False,"","cap"),(self.b.BASE,))

    def test_dimensions(self):
        s=self.b.TakeSettings()
        for size in self.b.SIZES:
            for step in (1,4,7):
                n,w,h=s.dimensions(step,size)
                self.assertEqual(n,step)
                self.assertEqual(w*5,h*4)
                self.assertEqual((w%16,h%16),(0,0))
            for wrong in (True,0,8,2.1):
                with self.assertRaises(ValueError):
                    s.dimensions(wrong,size)
