import unittest

try:
    from hair_light import HAIR, cv, np, summarize
except ImportError:
    np=None


@unittest.skipIf(np is None,"Needs OpenCV and NumPy")
class HairLight(unittest.TestCase):
    def test_pixel_domains(self):
        im=np.full((192,192,3),150,np.uint8)
        labels=np.ones(im.shape[:2],np.uint8)
        labels[:60]=HAIR
        im[:60]=35
        box=(55,72,80,85)
        origin=(0,-16,192)
        row,m=summarize(im,labels,origin,box,(192,192,3))
        self.assertEqual(row["coverage"],1.)
        self.assertLess(row["delta"],-30)
        self.assertFalse(m[:16].any())
        self.assertFalse(m[60:].any())
        self.assertFalse(m[:,0].any())
        # Very clipped hair must not be reported as a good exposure match.
        row,_=summarize(im,labels,(0,-73,192),(55,18,80,85),(192,192,3))
        self.assertLess(row["coverage"],.9)
        self.assertNotIn("delta",row)

    def test_sparse(self):
        im=np.zeros((192,192,3),np.uint8)
        grid=np.ones(im.shape[:2],np.uint8)
        grid[45:52,50:53]=HAIR
        row,_=summarize(im,grid,(0,0,192),(55,72,80,85),im.shape)
        self.assertNotIn("delta",row)
        self.assertEqual(row["hair_pixels"],0)
