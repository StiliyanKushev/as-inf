"""Complementary region comparisons between two finished Alex posts.

The images must already share one generated scene, size and camera. Only
the existing differences between them can enter either output. No identity
inference, new generation, reference photo, warping or remote services.
"""
from pathlib import Path

import cv2 as cv
import numpy as np


REGIONS=("off","all","eyes","middle","nose","mouth","skin")


def ellipses(shape,face,region):
    """Fixed fractions of the eye spacing and mouth width on both renders."""
    if region not in ("eyes","middle","nose","mouth"):
        raise ValueError("Check region")
    xy=np.asarray(face[4:14],float).reshape(5,2)
    if not np.isfinite(xy).all() or min(face[2:4])<64:
        raise ValueError("Need one well-resolved face")
    def axes(points):
        d=points[1]-points[0]
        return np.linalg.norm(d),float(np.rad2deg(np.arctan2(d[1],d[0])))
    span,angle=axes(xy[:2])
    if not 16<=span<=face[2]:
        raise ValueError("Eye landmarks unreliable")
    out=np.zeros(shape,np.uint8)
    def fill(at,rx,ry,rotation):
        center=tuple(np.rint(at).astype(int))
        cv.ellipse(out,center,(round(rx),round(ry)),rotation,0.,360.,1,-1)
    if region in ("eyes","middle"):
        for centre in xy[:2]:
            fill(centre,.43*span,.255*span,angle)
    if region in ("nose","middle"):
        fill(xy[2],.32*span,.31*span,angle)
    if region in ("mouth","middle"):
        mouth,tilt=axes(xy[-2:])
        if not .13*span<=mouth<=1.55*span:
            raise ValueError("Mouth landmarks unreliable")
        fill(xy[-2:].mean(0),.55*mouth+.105*span,.245*span,tilt)
    return out


def weights(face_a,face_b,skin_a,skin_b,region):
    if (skin_a.shape!=skin_b.shape or skin_a.ndim!=2 or region not in REGIONS):
        raise ValueError("Check region or mask size")
    if region in ("off","all"):
        return np.full(skin_a.shape,255 if region=="all" else 0,dtype=np.uint8)
    if region=="skin":
        # Include only areas the parser marked as skin in both inputs, with
        # extra protection against closed eyelids, lips and the nose.
        area=((skin_a>0)&(skin_b>0)).astype(np.uint8)
        for f in (face_a,face_b):
            area[ellipses(area.shape,f,"middle")>0]=0
        if np.count_nonzero(area)<200:
            raise ValueError("Insufficient shared skin")
    else:
        area=ellipses(skin_a.shape,face_a,region)|ellipses(skin_b.shape,face_b,region)
    y,x=np.nonzero(area)
    if not len(y):
        raise ValueError("No visible region")
    span=np.clip((face_a[2]+face_b[2])*.021,3.,10.)
    pad=round(span+4)
    sl=np.s_[max(0,y.min()-pad):y.max()+pad,max(0,x.min()-pad):x.max()+pad]
    inner=area[sl]
    dist=lambda m:cv.distanceTransform(m,cv.DIST_L2,cv.DIST_MASK_PRECISE)
    # Symmetric one-sided distance to a centred boundary. Stay fully inside
    # the skin for the skin-only comparison.
    t=(dist(inner)-.5)/span if region=="skin" else .5+(dist(inner)-dist(1-inner))/(2*span)
    t=t.clip(0.,1.)
    out=np.zeros_like(area)
    out[sl]=np.rint(t*t*(3.-2.*t)*255).astype(np.uint8)
    return out


def composite(a,b,w):
    """Integer rounding gives exact complements and never extrapolates."""
    if a.shape!=b.shape or a.ndim!=3 or a.shape[2]!=3 or w.shape!=a.shape[:2]:
        raise ValueError("Expected registered images")
    if any(t.dtype!=np.uint8 for t in (a,b,w)):
        raise ValueError("Expected 8 bit images")
    out=a.copy()
    active=w>0
    m=w[active,None].astype(np.uint16)
    out[active]=(a[active]*(255-m)+b[active]*m+127)//255
    return out


class FeatureStudy:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required":{"portrait":("IMAGE",),"finish":("IMAGE",),
                            "region":(list(REGIONS),),
                            "outside":("BOOLEAN",{"default":False})}}

    RETURN_TYPES=("IMAGE","MASK","STRING")
    RETURN_NAMES=("image","finish_weight","status")
    CATEGORY="AlexLab/studies"
    FUNCTION="apply"
    DESCRIPTION="Select which parts of an existing finish to compare on a single generated scene."

    def apply(self,portrait,finish,region,outside):
        import folder_paths
        import torch
        from . import measured
        if (portrait.shape!=finish.shape or portrait.ndim!=4 or
                portrait.shape[0]!=1 or portrait.shape[-1]!=3 or region not in REGIONS):
            raise ValueError("Use one same-size post pair")
        def bgr(img):
            t=img[0].detach().cpu().float()
            if not torch.isfinite(t).all():
                raise ValueError("Non-finite pixels")
            return t.mul(255).round().clamp(0,255).byte().numpy()[:,:,::-1].copy()
        a,b=bgr(portrait),bgr(finish)
        if region in ("off","all"):
            mask=np.full(a.shape[:2],255 if region=="all" else 0,np.uint8)
        else:
            try:
                meta=measured(Path(folder_paths.models_dir)/"alexlab",a,b,fixed=True)
                mask=weights(*meta[:4],region)
            except ValueError as exc:
                empty=torch.zeros_like(portrait[:,:,:,0],device="cpu")
                return portrait,empty,"Unchanged. "+str(exc)
        m=255-mask if outside else mask
        x=composite(a,b,m)
        output=torch.from_numpy(x[:,:,::-1].copy()).float()/255.
        msg=("Outside " if outside else "Inside ")+region
        return output.unsqueeze(0).to(portrait),torch.from_numpy(m[None]).float()/255.,msg
