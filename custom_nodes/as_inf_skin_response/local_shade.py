"""Transfer broad light from a generated scene to another decode of that scene.

A bounded adaptation of the lightness residual idea in PixlStash. Compare
a same-grid estimate with two estimates aligned by five facial landmarks.
The skin pixels used for measurement and the output coverage are separate.
"""
from pathlib import Path

import cv2 as cv
import numpy as np


METHODS=("off","grid","aligned","shared","cautious","rolloff","linear")


def shade_output(edit,b,change,method):
    """Compare additive L* with dark-tone protection and linear RGB exposure."""
    if method=="linear":
        # Above L* 8, relative Y is ((L* + 16) / 116)^3. Clamp the denominator
        # to limit exposure changes of pixels darker than the measured skin.
        src=edit.astype(np.float32)/255
        lin=np.where(src<=.04045,src/12.92,((src+.055)/1.055)**2.4)
        ratio=(1.+change/np.maximum(b[:,:,0]+16.,48.))**3
        scaled=lin*ratio[:,:,None]
        tone=np.where(scaled<=.0031308,12.92*scaled,1.055*scaled**(1/2.4)-.055)
        output=tone*255
    else:
        if method=="rolloff":
            # Gradually vanish in the shadows. Do not lift black sunglasses
            # or darken their small reflections the same amount as midtones.
            span=np.clip((b[:,:,0]-3.)/29.,0.,1.)
            change=change*span*span*(3.-2.*span)
        moved=b.copy()
        moved[:,:,0]+=change
        offset=cv.cvtColor(moved,cv.COLOR_LAB2BGR)-cv.cvtColor(b,cv.COLOR_LAB2BGR)
        output=edit.astype(np.float32)+255*offset
    if method in ("rolloff","linear"):
        # Fade increases near the highlight limit and preserve the original
        # headroom in all channels to the nearest available 8-bit level.
        if method=="linear":
            gain=np.maximum(0.,output-edit)
            cap=(255.-edit)/np.maximum(gain,1.)
            limit=np.minimum(1.,np.min(np.where(gain>0,cap,1.),axis=2))
            output=np.where((change>0)[:,:,None],edit+(output-edit)*limit[:,:,None],output)
        output=np.clip(output,(edit>0).astype(np.float32),255.-(edit<255))
    return np.rint(output.clip(0,255)).astype(np.uint8)


def agreement(common,all_skin):
    """Reduce corrections that depend on the precise face alignment.

    Compare signed guide-minus-edit L* on matched locations with the medians
    of the two independently parsed faces. A disagreement in sign is a veto.
    """
    if not np.isfinite((common,all_skin)).all():
        raise ValueError("Invalid light measurements")
    if common*all_skin<=0:
        return 0.
    lower=min(abs(common),abs(all_skin))
    upper=max(abs(common),abs(all_skin))
    # Avoid an abrupt threshold. Require both measurements to be appreciable.
    evidence=np.clip((lower-1.5)/4.,0.,1.)
    return float((lower/upper)*evidence*evidence*(3.-2.*evidence))


def coverage(mask,width):
    """Cover both eyelids and lips while damping offsets at the outside border."""
    support=(mask>0).astype(np.uint8)
    # A thin strand across one cheek can split the skin area. Do not join
    # every island with a convex hull. Only close gaps much smaller than an eye.
    r=max(1,round(.024*width))
    kernel=cv.getStructuringElement(cv.MORPH_ELLIPSE,(2*r+1,2*r+1))
    closed=cv.morphologyEx(support,cv.MORPH_CLOSE,kernel)
    contours,_=cv.findContours(closed,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)
    whole=np.zeros_like(support,dtype=np.float32)
    cv.drawContours(whole,contours,-1,1.,cv.FILLED)
    sigma=max(1.5,.041*width)
    k=2*round(2.5*sigma)+1
    alpha=cv.GaussianBlur(whole,(k,k),sigma)
    # Keep an exact zero where the 8-bit exported mask would round to zero.
    return np.where(alpha>=1./255,alpha.clip(0,1),0).astype(np.float32)


def local_shade(guide,edited,old,new,before,after,transform,method,amount,fraction):
    """Work in a crop on the edited grid. No pixels or texture are pasted."""
    if (guide.ndim!=3 or guide.shape!=edited.shape or guide.shape[-1]!=3 or
            guide.dtype!=np.uint8 or edited.dtype!=np.uint8 or
            before.shape!=guide.shape[:2] or after.shape!=before.shape):
        raise ValueError("Check frames and masks")
    if method not in METHODS or not (0<=amount<=1 and .075<=fraction<=.25):
        raise ValueError("Check shade controls")
    h,w=before.shape
    alpha=np.zeros((h,w),np.float32)
    if method=="off" or amount==0 or np.array_equal(guide,edited):
        return edited,alpha,"Off"
    if (not np.isfinite(transform).all() or transform.shape!=(2,3) or
            min(old[2],new[2])<60 or not np.isfinite(new[:4]).all()):
        raise ValueError("Unstable face registration")
    ys,xs=np.where(after)
    if len(ys)<400:
        raise ValueError("Skin area too small")
    width=float(new[2])
    sigma=max(1.,width*fraction)
    radius=round(3*sigma)
    pad=radius+round(.2*width)
    x0=max(0,int(xs.min())-pad)
    y0=max(0,int(ys.min())-pad)
    sl=np.s_[y0:ys.max()+pad+1,x0:xs.max()+pad+1]
    area=after[sl].astype(np.uint8)
    edit=edited[sl]
    size=(area.shape[1],area.shape[0])
    # Even the unregistered control has to pass the same pair checks.
    m=transform.copy().astype(np.float64)
    m[:,2]-=(x0,y0)
    warped=cv.warpAffine(guide,m,size,flags=cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101)
    both=area*cv.warpAffine(before,m,size,flags=cv.INTER_NEAREST)
    inset=round(.018*width)
    kernel=cv.getStructuringElement(cv.MORPH_ELLIPSE,(2*inset+1,)*2)
    inner=cv.erode(both,kernel).astype(bool)

    def lab(frame):
        return cv.cvtColor(frame.astype(np.float32)/255,cv.COLOR_BGR2LAB)
    a,b=lab(warped),lab(edit)
    inner&=(a[:,:,0]>6)&(a[:,:,0]<97)&(b[:,:,0]>6)&(b[:,:,0]<97)
    n=inner.sum()
    if n<max(360,.12*new[2]*new[3]) or n<.22*len(ys):
        raise ValueError("Too little common skin")
    middle=np.median(a[inner]-b[inner],axis=0)
    if abs(middle[0])>24 or np.max(np.abs(middle[1:]))>16:
        raise ValueError("Large lighting or complexion difference")
    def smooth(p):
        return cv.GaussianBlur(p,(2*radius+1,)*2,sigma)
    strength=amount
    if method=="grid":
        field=smooth(lab(guide[sl])[:,:,0]-b[:,:,0])
    elif method=="aligned":
        field=smooth(a[:,:,0]-b[:,:,0])
    else:
        # Estimate using only comparable skin pixels, and fall back to
        # the robust median where there are no samples, e.g. over glasses.
        local=a[:,:,0]-b[:,:,0]-middle[0]
        weights=inner.astype(np.float32)
        field=middle[0]+smooth(weights*local.clip(-12.,12.))/(smooth(weights)+.045)
        if method in ("cautious","rolloff","linear"):
            # Use unregistered medians so alignment cannot bias both estimates.
            original_L=lab(guide[before>0].reshape(-1,1,3))[:,:,0]
            broad=float(np.median(original_L)-np.median(b[:,:,0][area>0]))
            strength*=agreement(float(middle[0]),broad)
            if strength<.02:
                return edited,alpha,f"Unchanged. Weak evidence {middle[0]:+.2f}, {broad:+.2f}"
            # Avoid transferring local extrema caused by moving lips, eyebrow
            # highlights or shadows in the mouth of a smiling source face.
            field=middle[0]+(field-middle[0]).clip(-4.,4.)*.5
    m=coverage(area,width)
    change=m*field.clip(-16.,16.)*strength
    output=edited.copy()
    output[sl]=shade_output(edit,b,change,method)
    alpha[sl]=m
    status=(f"{method}, width {width:.1f}, sigma {sigma:.2f}, median aligned delta {middle[0]:+.2f}, "
            f"applied {strength:.3f}")
    return output,alpha,status


class ShadeStudy:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required":{"scene":("IMAGE",),"edited":("IMAGE",),
                            "method":(list(METHODS),),
                            "amount":("FLOAT",{"min":0.,"max":1.,"step":.05,"default":.6}),
                            "fraction":("FLOAT",{"min":.075,"max":.25,"step":.005,"default":.1})}}
    RETURN_TYPES=("IMAGE","MASK","STRING")
    RETURN_NAMES=("image","coverage","status")
    CATEGORY="AlexLab/studies"
    FUNCTION="apply"
    DESCRIPTION="Compare broad light between a synthetic scene and its identity edit."

    def apply(self,scene,edited,method,amount,fraction):
        import torch
        if not (scene.shape==edited.shape and scene.ndim==4 and
                scene.shape[0]==1 and scene.shape[3]==3):
            raise ValueError("Use one same-size generated pair")
        if method not in METHODS or not (0<=amount<=1 and .075<=fraction<=.25):
            raise ValueError("Check shade controls")
        def skip(msg):
            return edited,torch.zeros_like(edited[:,:,:,0],device="cpu"),msg
        if method=="off" or amount==0:
            return skip("Off")
        import folder_paths
        from . import measured
        def bgr(img):
            t=img[0].detach().cpu().float()
            if not torch.isfinite(t).all():
                raise ValueError("Non-finite pixels")
            return t.mul(255).round().clamp(0,255).byte().numpy()[:,:,::-1].copy()
        a,b=bgr(scene),bgr(edited)
        try:
            meta=measured(Path(folder_paths.models_dir)/"alexlab",a,b)
            result,m,msg=local_shade(a,b,*meta,method,amount,fraction)
        except ValueError as exc:
            return skip("Unchanged. "+str(exc))
        arr=torch.from_numpy(result[:,:,::-1].copy()).float()/255.
        changed=torch.from_numpy(np.any(b!=result,axis=2))[:,:,None]
        output=torch.where(changed,arr,edited[0].detach().cpu().float())
        return output.unsqueeze(0).to(edited),torch.from_numpy(m[None]),msg
