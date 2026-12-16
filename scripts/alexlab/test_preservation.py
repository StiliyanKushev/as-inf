"""Identity composition and shadow profile controls. No model inputs needed."""
from pathlib import Path
import sys
import unittest

try:
    import cv2
    import numpy as np
except ImportError:
    cv2=None


@unittest.skipIf(cv2 is None,"Needs OpenCV and NumPy")
class Preservation(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
        self.addCleanup(sys.path.pop,0)
        from custom_nodes.as_inf_scene_lock import keep
        self.k=keep
        self.base=np.full((120,96,3),146,np.uint8)
        self.mask=np.zeros((120,96),np.uint8)
        self.mask[24:66,26:60]=1

    def test_observation_crop_bounds(self):
        area=self.k.Foreground.area
        class Fixture:
            def __init__(self,box):
                self.locate=lambda image:box
        for box,expected in [
                ((48,60,10,20),(24,34,48)),
                ((84,18,16,24),(38,0,58)),
                ((10,96,60,120),(0,24,96))]:
            self.assertEqual(area(Fixture(box),self.base),expected)

    def test_observation_questions(self):
        from observe import probe
        g,keys=probe("fixture.png",(7,2,80))
        self.assertEqual(len(keys),5)
        self.assertEqual(len(set(keys.values())),5)
        self.assertEqual(g["3"]["inputs"],dict(image=["1",0],width=80,height=80,x=7,y=2))
        inputs={name:g[g[key]["inputs"]["source"][0]]["inputs"]
                for name,key in keys.items()}
        full=inputs["full"].copy()
        local=inputs["local"].copy()
        self.assertEqual(full.pop("image"),["1",0])
        self.assertEqual(local.pop("image"),["4",0])
        self.assertEqual(full,local)

    def test_motion_proxy(self):
        from motion import angle, change, frames, expression
        params=dict(mouthSmileLeft=.2,mouthSmileRight=.6,jawOpen=.7,mouthPucker=.1,
                    eyeBlinkLeft=1.,eyeBlinkRight=.9,eyeSquintLeft=.2,eyeSquintRight=.2)
        np.testing.assert_allclose(expression(params),[.4,.7,.1,.95,.2])
        degrees=np.deg2rad(28.)
        s,c=np.sin(degrees),np.cos(degrees)
        a,b=angle(2*np.array([[c,0,s],[0,1,0],[-s,0,c]]))
        np.testing.assert_allclose(a,[0,28,0],atol=1.e-6)
        self.assertEqual(change(np.eye(3),b),28)
        self.assertEqual(change(b,b),0)
        with self.assertRaises(ValueError):
            angle(np.zeros((3,3)))
        crop=list(frames(self.base,(1,1,10,20)))
        self.assertEqual([x.shape[0] for x in crop],[42,48,54])
        self.assertTrue(all(x.shape[0]==x.shape[1] for x in crop))

    def test_controlled_pose_variants(self):
        from pose_trial import ORIGINAL, VARIANTS, treatments, finish
        original=ORIGINAL+"A white sweater."
        with self.assertRaises(ValueError):
            treatments(original,"Missing detail")
        words=treatments(original,"She wears sunglasses.")
        self.assertEqual(len(VARIANTS),6)
        reference=None
        for portrait,wording in VARIANTS:
            g,stages=finish(Path("scene.png"),portrait,words[wording],125)
            self.assertEqual(stages["scene"],["100",0])
            self.assertIn("sunglasses",g["13"]["inputs"].pop("text"))
            self.assertIn("persona_",g["105"]["inputs"].pop("image"))
            if reference is None:
                reference=g
            self.assertEqual(g,reference)

    def test_composite(self):
        changed=self.base+20
        a=self.k.soften(self.mask,7)
        self.assertTrue((a[:16]==0).all())
        self.assertTrue((a[self.mask!=0]==1).all())
        self.assertTrue(0<a[23,40]<1)
        for amt in (0.,.5,1.):
            out=self.k.composite(self.base,changed,a,amt)
            self.assertTrue(np.array_equal(out[a==0],self.base[a==0]))
            error=np.max(np.abs(out[self.mask!=0].astype(int)-146))
            self.assertAlmostEqual(error,20-20*amt,delta=2.)

    def test_invalid_support(self):
        for m in (np.zeros_like(self.mask),np.ones_like(self.mask)):
            with self.assertRaises(ValueError):
                self.k.soften(m,8)
        with self.assertRaises(ValueError):
            self.k.fit_edit(self.base,self.base[:80])
        with self.assertRaises(ValueError):
            self.k.composite(self.base,self.base,self.mask.astype(float)*np.nan)

    def test_profile(self):
        from plaza_light import transition,standard
        self.assertAlmostEqual(transition(np.clip(np.arange(41.)-10,0.,20.)),12.)
        self.assertTrue(np.isnan(transition(np.zeros(41))))
        with self.assertRaises(ValueError):
            standard(self.base[:50])

    def test_pixel_grid(self):
        from decoder_check import parity
        y,x=np.mgrid[:256,:320].astype(np.float32)
        flat=90.+.125*x+.0625*y
        self.assertAlmostEqual(parity(flat)["x_median_abs"],0.)
        for key,pattern in (("x",x),("y",y),("xy",x+y)):
            result=parity(flat+(1.-2.*(pattern%2))*.875)
            self.assertEqual(result["flat"],result["tiles"])
            for k in ("x","y","xy"):
                self.assertAlmostEqual(result[k+"_signed"],.875 if k==key else 0.)
            self.assertAlmostEqual(parity(flat-(1.-2.*(pattern%2))*.875)[key+"_signed"],-.875)
        self.assertEqual(parity(flat*0.)["flat"],0)
        with self.assertRaises(ValueError):
            parity(flat,31)
        with self.assertRaises(ValueError):
            parity(flat,flat_source=flat[:,1:])
        self.assertEqual(parity(flat,flat_source=flat*0.)["flat"],0)

    def test_grid_after_resize(self):
        from decoder_check import parity,tracked_views,luminance
        x=np.arange(1024)
        grid=np.broadcast_to((128+4*(1-2*(x%2))).astype(np.uint8)[None,:,None],
                             (1280,1024,3))
        frames=tracked_views(grid)
        self.assertEqual(set(frames),{"native","post","jpeg90"})
        y=luminance(frames["post"])
        self.assertLess(abs(parity(y)["x_signed"]),.05)
        v=parity(y,origin_shape=grid.shape[:2])
        self.assertGreater(v["x_signed"],2.5)
        self.assertLess(abs(v["xy_signed"]),.01)

    def test_shadow(self):
        from plaza_light import shadow
        for w in (1088,1080):
            y,x=np.ogrid[:w*5//4,:w]
            for source in (False,True):
                dark_side=y < .73*(x-(724-279*source)*w/1088)+(1152+source*8)*w/1088
                img=np.where(dark_side,70,130).astype(np.uint8)
                result=shadow(cv2.cvtColor(img,cv2.COLOR_GRAY2BGR),source)
                self.assertEqual(result["n"],39)
                self.assertAlmostEqual(result["difference"],60)
                self.assertGreater(result["peak_vertical_slope"],38)
                self.assertLess(result["edge20_80_px"],1.5)

    def test_shade(self):
        from custom_nodes.as_inf_scene_lock.shade import apply, smooth_guide
        x=np.tile(np.linspace(0,1,320,dtype=np.float32)[None,:,None],(96,1,3))
        y=np.full((120,100),.265,np.float32)
        self.assertTrue(np.allclose(smooth_guide(y,7),y,atol=2e-6))
        self.assertTrue(np.array_equal(apply(x)[0],x))
        self.assertTrue(np.array_equal(apply(x,"curve",0.)[0],x))
        selected=np.ones(x.shape[:2],np.float32)
        selected[30:]=0.
        for mode in ("curve","guided"):
            out,gain=apply(x,mode,1.,9,selected)
            self.assertTrue(np.array_equal(x[30:],out[30:]))
            self.assertTrue(np.array_equal(x[:,200:],out[:,200:]))
            self.assertTrue(np.all(out>=x))
            self.assertTrue(np.all(np.diff(out[0,:,0])>=-1e-6))
            self.assertTrue(np.all(out[:30,10:65]>x[:30,10:65]))
            self.assertEqual(out.max(),1.)
            self.assertFalse(gain[30:].any())
            self.assertLessEqual(gain.max(),1.)
            self.assertTrue(np.array_equal(out[:,:,0],out[:,:,2]))
        for bad in (dict(mode="unknown"),dict(stops=1.1),dict(radius=0),
                    dict(mask=selected[:-1]),dict(mask=selected*np.nan)):
            with self.assertRaises(ValueError):
                apply(x,**bad)

    def test_texture_field(self):
        from custom_nodes.as_inf_scene_lock.texture import apply,field
        x=np.zeros((480,400,3),np.float32)
        x[:240]=[.2,.19,.15]
        x[240:]=[.88,.76,.9]
        a=field(x.shape[:2],1,True)
        b=field(x.shape[:2],1,False)
        self.assertAlmostEqual(a.std(),1.,delta=.01)
        self.assertAlmostEqual(b.std(),1.,delta=.01)
        self.assertAlmostEqual((a[:,1:]*a[:,:-1]).mean(),.2/1.04,delta=.01)
        self.assertAlmostEqual((b[:,1:]*b[:,:-1]).mean(),0.,delta=.01)
        self.assertIs(apply(x,"off",3.,1),x)
        self.assertIs(apply(x,"shadow",0.,1),x)
        d=apply(x,"shadow",1.25,1)-x
        self.assertGreater(d[:240].std(),d[240:].std()*2)
        self.assertLess(abs(d.mean()),.0001)
        np.testing.assert_allclose(d[:,:,0],d[:,:,1],atol=1.e-7)
        np.testing.assert_array_equal(d,apply(x,"shadow",1.25,1)-x)
        x[:,:,2]=1.
        np.testing.assert_array_equal(x,apply(x,"shadow",3.,1))
        for mode,amount,seed in [("bad",2,3),("shadow",9,2),("shadow",1,-1)]:
            with self.assertRaises(ValueError):
                apply(x,mode,amount,seed)

    def test_texture_roundoff(self):
        from custom_nodes.as_inf_scene_lock.texture import apply
        x=np.random.default_rng(42).integers(0,256,(340,315,3),dtype=np.uint8)
        def diff(whole,amount):
            image=apply(x.astype(np.float32)/255.,"shadow",amount,5,whole_steps=whole)
            self.assertTrue(np.all((image>=0)&(image<=1)))
            return (image*255.).astype(np.uint8).astype(np.int16)-x
        self.assertLess(float(diff(False,.1).mean()),-.4)
        np.testing.assert_array_equal(diff(True,.01),0)
        for strength in (.1,1.25,4.5):
            d=diff(True,strength)
            self.assertLess(abs(float(d.mean())),.03)
            self.assertEqual(int(np.ptp(d,axis=2).max()),0)

    def test_klein_timing(self):
        try:
            import torch
        except ImportError:
            self.skipTest("ComfyUI needs torch")
        from custom_nodes.as_inf_scene_lock.odds import split_at,KeyBias,KleinOdds
        from turn_trial import ODDS,patch_odds
        from pose_trial import finish
        cutoff=split_at(torch.tensor([1.,.8,.5,.3,0.]))
        self.assertAlmostEqual(cutoff,.9)
        with self.assertRaises(ValueError):
            split_at(torch.tensor([1.,.2,0.]))
        with self.assertRaises(ValueError):
            split_at(torch.tensor([1.,.4,.8,.2,0.]))
        z=torch.zeros((1,2,18,4))
        opts=dict(reference_image_num_tokens=[7,3],total_blocks=24,block_type="single",
                  block_index=8,sigmas=torch.tensor([1.]))
        for label,(window,multiplier) in ODDS.items():
            g,_=finish(Path("scene.png"),"front","Use the portrait",1)
            patch_odds(g,label)
            if window=="off":
                self.assertEqual(g["34"]["inputs"]["model"],["10",0])
                self.assertEqual(KleinOdds().apply(1,None,"off",2.),(1,))
                continue
            self.assertEqual(g["153"]["inputs"]["window"],window)
            self.assertEqual(g["34"]["inputs"]["model"],["153",0])
            patch=KeyBias(window,multiplier,cutoff)
            for step in (1.,.8,.5,.3):
                opts["sigmas"]=torch.tensor([step])
                mask=patch(z,z,z,opts)["attn_mask"]
                self.assertEqual(mask.shape,(1,1,1,18))
                self.assertEqual(mask[...,:15].abs().sum(),0.)
                expected=multiplier if window in ("every","first" if step==1. else "later") else 1.
                weights=mask.softmax(dim=-1).flatten()
                self.assertAlmostEqual(float(weights[-1]/weights[0]),expected,places=5)
        self.assertEqual(patch(z,z,z,{**opts,"block_index":7}),{})
        self.assertEqual(patch(z,z,z,{"block_type":"double"}),{})
        with self.assertRaises(ValueError):
            patch(z,z,z,{**opts,"reference_image_num_tokens":[2]})
        with self.assertRaises(ValueError):
            patch(z,z,z,opts,attn_mask=z)

    def test_texture_node(self):
        try:
            import torch
        except ImportError:
            self.skipTest("ComfyUI needs torch")
        from custom_nodes.as_inf_scene_lock import LumaTexture
        from texture_trial import graph,MODES
        node=LumaTexture()
        frame=torch.full((2,61,24,3),.2)
        self.assertIs(node.apply(frame,"off",.1,1)[0],frame)
        a=node.apply(frame,"white",1.,2**53-1)[0]
        self.assertEqual(a.shape,frame.shape)
        self.assertFalse(torch.equal(a[0],a[1]))
        for v,(mode,amount) in MODES.items():
            g,out=graph(Path("input.png"),v)
            self.assertEqual(out,{"final":["11",0]})
            self.assertEqual(g["11"]["inputs"]["mode"],mode)
            self.assertEqual(g["11"]["inputs"]["amount"],amount)

    def test_shadow_node_batch(self):
        try:
            import torch
        except ImportError:
            self.skipTest("ComfyUI needs torch")
        from custom_nodes.as_inf_scene_lock import ShadowExposure
        node=ShadowExposure()
        frame=torch.full((2,32,24,3),.2)
        a,_=node.apply(frame,"off",1.,9)
        self.assertIs(a,frame)
        protect=torch.ones((2,32,24))
        protect[1]=0.
        out,gain=node.apply(frame,"guided",.5,9,protect)
        self.assertTrue((out[0]>frame[0]).all())
        self.assertTrue(torch.equal(out[1],frame[1]))
        self.assertFalse(gain[1].any())
        broad,_=node.apply(frame,"guided",.5,9,protect[:1])
        self.assertTrue(torch.equal(broad[1],out[0]))
        with self.assertRaises(ValueError):
            node.apply(frame,"guided",.5,9,protect[:,:20])

    def test_shadow_modes(self):
        from shadow_trials import MODES,graph
        from custom_nodes.as_inf_scene_lock.edge import adjust
        brick=np.tile(np.array([[66,51,46],[161,124,99]],np.uint8),(48,1,1)).repeat(544,axis=1)
        old,weak=adjust(brick,"isolated",1.35)
        _,strong=adjust(brick,"relative",1.35)
        self.assertLess(float(weak[15,544]),.1)
        self.assertGreater(float(strong[15,544]),.9)
        self.assertTrue(np.array_equal(brick[:,650:],old[:,650:]))
        bright=np.tile(np.array([[151]*3,[212]*3],np.uint8),(48,1,1)).repeat(544,axis=1)
        guarded,mask=adjust(bright,"shade",1.5)
        self.assertTrue(np.array_equal(guarded,bright))
        self.assertFalse(mask.any())
        _,keep=adjust(brick,"shade",1.5)
        self.assertGreater(float(keep[15,544]),.9)
        from plaza_light import shadow
        y,x=np.ogrid[:1350,:1080]
        step=y<(.64*(x*1088/1080-500)+1216.5)*1080/1088-.5
        frame=cv2.cvtColor(np.where(step,52,133).astype(np.uint8),cv2.COLOR_GRAY2BGR)
        profile=shadow(frame,adjacent=True)
        self.assertEqual(profile["difference"],81.)
        self.assertEqual(profile["n"],39)
        with self.assertRaises(ValueError):
            shadow(frame,True,adjacent=True)
        for key in MODES:
            g,out=graph("trial.png",key,edge_mode="relative")
            self.assertEqual(out,{"post":["13",0]})
            self.assertEqual(g["11"]["inputs"]["width"],1080)
            self.assertEqual(g["13"]["inputs"]["mode"],"relative" if key.endswith("edge") else "off")
            self.assertEqual(g["12"]["inputs"]["mode"],"off" if key in ("neutral","edge") else key.split("_")[0])

    def test_isolated_edges(self):
        from custom_nodes.as_inf_scene_lock.edge import adjust
        img=np.full((256,1088,3),170,np.uint8)
        img[:,:320]=110
        img[:,702::4]=100
        image,mask=adjust(img)
        self.assertGreater(mask[:,320].min(),.80)
        self.assertAlmostEqual(float(mask[:,780:990].max()),0.)
        self.assertTrue(np.all(image[:,800:990]==img[:,800:990]))
        self.assertTrue(np.all(image[:,319]>img[:,319]))
        self.assertTrue(np.all(image[:,320]<img[:,320]))
        untouched,_=adjust(img,protect=np.ones(mask.shape,np.float32))
        self.assertTrue(np.array_equal(untouched,img))

    def test_stage_boundary(self):
        try:
            import torch
        except ImportError:
            self.skipTest("PyTorch unavailable")
        from custom_nodes.as_inf_scene_lock import StoredPixels, EdgeControl
        x=torch.tensor([[[[.971,.0301,1.05],[0,1.0,-.8]]]])
        out,=StoredPixels().apply(x)
        self.assertTrue(torch.equal(StoredPixels().apply(out)[0],out))
        self.assertTrue(np.array_equal((out.numpy()*255).astype(np.uint8),
                                        np.clip(x.numpy()*255,0,255).astype(np.uint8)))
        self.assertTrue(torch.equal(EdgeControl().apply(x,"off",1,.5)[0],x))

    def test_preserve_tensor(self):
        try:
            import torch
        except ImportError:
            self.skipTest("PyTorch unavailable")
        from custom_nodes.as_inf_scene_lock import KeepScene
        base=torch.rand(1,120,96,3)
        edited=torch.rand(2,240,192,3)
        mask=torch.from_numpy(self.mask)[None]
        out,m=KeepScene().apply(base,edited,.3,5,mask)
        expected=base.expand_as(out)
        self.assertEqual(len(out),2)
        self.assertTrue(torch.equal(out[m==0],expected[m==0]))
        self.assertFalse(torch.equal(out[m>0],expected[m>0]))
