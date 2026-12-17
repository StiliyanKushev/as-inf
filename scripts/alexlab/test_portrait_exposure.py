import unittest

from portrait_exposure import adjust


class Exposure(unittest.TestCase):
    def test_only_portrait(self):
        source={"100":{"class_type":"LoadImage","inputs":{"image":"img.png"}},
                "105":{"class_type":"LoadImage","inputs":{"image":"person.png"}},
                "106":{"class_type":"ImageCrop","inputs":dict(image=["105",0],width=640,height=640,x=192,y=16)},
                "107":{"class_type":"VAEEncode","inputs":dict(pixels=["106",0],vae=["12",0])}}
        self.assertEqual(adjust(source,"native"),source)
        for variant,loss in (("half",.5),("quarter",.75),("roundtrip",0)):
            graph=adjust(source,variant)
            self.assertEqual(graph["751"]["inputs"],dict(image=["106",0],source="sRGB",destination="linear"))
            self.assertEqual(graph["752"]["inputs"]["color"],0)
            self.assertEqual(graph["753"]["inputs"]["blend_factor"],loss)
            self.assertEqual(graph["753"]["inputs"]["blend_mode"],"normal")
            self.assertEqual(graph["754"]["inputs"],dict(image=["753",0],source="linear",destination="sRGB"))
            self.assertEqual(graph["107"]["inputs"]["pixels"],["754",0])
            self.assertEqual(source["107"]["inputs"]["pixels"],["106",0])
            self.assertEqual(graph["100"],source["100"])
            with self.assertRaises(ValueError):
                adjust(graph,"half")
        with self.assertRaises(ValueError):
            adjust(source,"dark")
