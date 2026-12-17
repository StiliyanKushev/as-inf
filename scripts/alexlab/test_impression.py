from collections import Counter
import unittest

from impression import plan,cards


class Comparison(unittest.TestCase):
    def rows(self):
        for topic,b,scene,n,settings,_ in plan():
            for v,stage,_ in settings:
                yield {"batch":b,"scene":scene,"seed":n,"variant":v,
                       "digests":{"off":scene+"o","post":scene+"p"+v},
                       "outputs":{k:"example.png" for k in ("off","post")}}

    def test_assignment(self):
        rows=list(self.rows())
        deck=cards(rows)
        self.assertEqual(len(deck),16)
        self.assertEqual(len({d['scene'] for d in deck}),16)
        self.assertEqual(len({d['id'] for d in deck}),16)
        self.assertEqual(Counter(d["choice"] for d in deck),{0:8,1:8})
        self.assertTrue(all(c["frames"][0]["sha"]!=c["frames"][1]["sha"] for c in deck))
        self.assertEqual(deck,cards(rows[::-1]))
        self.assertEqual([],cards([r for r in rows if r["scene"]!="sofa"]))
        self.assertEqual(deck,cards([dict(scene="no",batch="archive")]+rows))
        rows[-1]["outputs"]["post"]="../bad.png"
        with self.assertRaises(ValueError):
            cards(rows)
