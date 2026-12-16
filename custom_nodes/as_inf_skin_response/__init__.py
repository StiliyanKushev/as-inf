"""Study of local contrast on paired synthetic decodes. Requires ASInfFaceLight.

Use only same-size render pairs from the same subject and scene. The masks come
from independent segmentations of both frames, at the same pixel coordinates.
No resampling, fitting, image synthesis or model fetching in this node.
"""
from importlib import import_module
from pathlib import Path
import hashlib

import cv2 as cv
import numpy as np


MODES=("off","reduce","increase","fine","middle","detail")


def ramp(x,lo,hi):
    t=np.clip((x-lo)/(hi-lo),0.,1.)
    return t*t*(3.-2.*t)


def planes(img):
    # Display-space luma differences in code levels. Use a scalar shared by
    # all channels so even a red hat cannot transfer its colour to the face.
    y=img.astype(np.float32)@np.array([.114,.587,.299],np.float32)
    a,b,c=(cv.GaussianBlur(y,(0,0),s) for s in (.8,2.,5.))
    edge=cv.magnitude(cv.Sobel(a,cv.CV_32F,1,0,scale=.125),
                      cv.Sobel(a,cv.CV_32F,0,1,scale=.125))
    gate=(1.-ramp(cv.dilate(edge,np.ones((3,3),np.uint8)),4.,16.))
    gate*=ramp(b,16.,48.)*(1.-ramp(b,204.,244.))
    return y-a,a-b,b-c,gate


def response(image,donor,first,second,method,amount):
    """Adjust part of luminance contrast while keeping channel offsets exact."""
    if (image.ndim!=3 or image.shape[-1]!=3 or image.shape!=donor.shape or
        image.dtype!=np.uint8 or donor.dtype!=np.uint8 or
        first.shape!=image.shape[:2] or first.shape!=second.shape):
        raise ValueError("Check frames and masks")
    if method not in MODES or not 0<=amount<=1:
        raise ValueError("Check operation")
    weights=np.zeros(image.shape[:2],dtype=np.float32)
    if method=="off" or amount==0:
        return image,weights,"Off"
    common=(first.astype(bool)&second.astype(bool)).astype(np.uint8)
    ys,xs=np.where(common)
    if len(ys)<400:
        raise ValueError("Too little shared skin")
    # Filters have a 20 pixel footprint. Only use the small region where
    # any adjustment is possible, with a margin beyond that footprint.
    sl=np.s_[max(0,ys.min()-24):ys.max()+25,max(0,xs.min()-24):xs.max()+25]
    mask=np.pad(common[sl],1)
    margin=cv.distanceTransform(mask,cv.DIST_L2,cv.DIST_MASK_PRECISE)[1:-1,1:-1]
    src=image[sl]
    a,b,c,u=planes(src)
    p,q,r,v=planes(donor[sl])
    m=ramp(margin,4.,9.)*np.minimum(u,v)
    if np.count_nonzero(m>.20)<128:
        raise ValueError("Too few low-gradient samples")
    if method=="reduce":
        change=-(b+c)
    elif method=="increase":
        change=b+c
    elif method=="fine":
        change=(p+q)-(a+b)
    elif method=="middle":
        change=r-c
    else:
        change=(p+q+r)-(a+b+c)
    # No write at protected pixels, no clipping that would alter colour.
    # Limit large outliers before scaling so fractional mixes cannot
    # unintentionally reach the full limit.
    low=-np.min(src,axis=2).astype(np.int16)
    high=255-np.max(src,axis=2).astype(np.int16)
    diff=np.rint(m*amount*np.clip(change,-10.,10.)).astype(np.int16)
    diff=np.clip(diff,low,high)
    out=image.copy()
    out[sl]=(src.astype(np.int16)+diff[:,:,None]).astype(np.uint8)
    weights[sl]=m
    return out,weights,f"{method} {amount:.2f} on {np.count_nonzero(diff)} pixels"


def protect(mask,face):
    """Reserve both eye sockets even when a closed lid was labelled skin."""
    out=mask.astype(np.uint8,copy=True)
    eyes=face[4:8].reshape(2,2)
    vec=eyes[1]-eyes[0]
    width=float(np.linalg.norm(vec))
    angle=float(np.rad2deg(np.arctan2(vec[1],vec[0])))
    if not np.isfinite(width) or width<12 or width>face[2]:
        raise ValueError("Check eye positions")
    for point in eyes:
        cv.ellipse(out,tuple(np.rint(point).astype(int)),
                   (round(.34*width),round(.19*width)),angle,0.,360.,0,-1)
    return out


def measured(root,first,second,*,fixed=False):
    import nodes
    if "ASInfFaceLight" not in nodes.NODE_CLASS_MAPPINGS:
        raise RuntimeError("Enable as_inf_scene_lock in this study install")
    helper=import_module(nodes.NODE_CLASS_MAPPINGS["ASInfFaceLight"].__module__)
    keep=import_module(".keep",package=helper.__package__)
    path=root/helper.PARSER
    with path.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest()!=helper.PARSER_SHA:
            raise RuntimeError("Unverified face parser")
    det=cv.FaceDetectorYN.create(keep.weights(root/"face_detection_yunet_2023mar.onnx"),
                                 "",(512,512),.75)
    a,b=[helper.head(im,det) for im in (first,second)]
    m=helper.align(a,b)
    delta=np.linalg.norm((a[4:14]-b[4:14]).reshape(5,2),axis=1)
    if fixed and delta.max()>.13*min(a[2],b[2]):
        raise ValueError("Different expressions or head positions")
    net=cv.dnn.readNetFromONNX(str(path))
    left,right=helper.skin(first,a,net),helper.skin(second,b,net)
    return a,b,left,right,m


def calibrated(root,first,second,protect_eyes):
    a,b,left,right,_=measured(root,first,second,fixed=True)
    return (protect(left,a),protect(right,b)) if protect_eyes else (left,right)


class Study:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required":{"base":("IMAGE",),"donor":("IMAGE",),"method":(list(MODES),),
                            "amount":("FLOAT",{"min":0.,"max":1.,"step":.05,"default":.5})},
                "optional":{"protect_eyes":("BOOLEAN",{"default":True})}}
    RETURN_TYPES=("IMAGE","MASK","STRING")
    RETURN_NAMES=("image","support","status")
    CATEGORY="AlexLab/studies"
    FUNCTION="apply"
    DESCRIPTION="Compare fine detail between two decodes of the same generated portrait."

    def apply(self,base,donor,method,amount,protect_eyes=True):
        import torch
        if not (base.shape==donor.shape and base.ndim==4 and
                base.shape[0]==1 and base.shape[3]==3):
            raise ValueError("Use one same-size generated pair")
        if method not in MODES or not 0<=amount<=1:
            raise ValueError("Check controls")
        def skip(msg):
            return base,torch.zeros_like(base[:,:,:,0],device="cpu"),msg
        if method=="off" or amount==0:
            return skip("Off")
        import folder_paths
        def bgr(img):
            t=img[0].detach().cpu().float()
            if not torch.isfinite(t).all():
                raise ValueError("Non-finite pixels")
            return t.mul(255).round().clamp(0,255).byte().numpy()[:,:,::-1].copy()
        a,b=bgr(base),bgr(donor)
        try:
            x,y=calibrated(Path(folder_paths.models_dir)/"alexlab",a,b,protect_eyes)
            result,m,msg=response(a,b,x,y,method,amount)
        except ValueError as exc:
            return skip("Unchanged. "+str(exc))
        arr=torch.from_numpy(result[:,:,::-1].copy()).float()/255.
        changed=torch.from_numpy(np.any(a!=result,axis=2))[:,:,None]
        output=torch.where(changed,arr,base[0].detach().cpu().float())
        return output.unsqueeze(0).to(base),torch.from_numpy(m[None]),msg


from .local_shade import ShadeStudy
from .feature_study import FeatureStudy

NODE_CLASS_MAPPINGS={"ASInfStudyDetail":Study,"ASInfStudyShade":ShadeStudy,
                     "ASInfStudyFeature":FeatureStudy}
NODE_DISPLAY_NAME_MAPPINGS={"ASInfStudyDetail":"AlexLab · Matched skin contrast study",
                            "ASInfStudyShade":"AlexLab · Shading study",
                            "ASInfStudyFeature":"AlexLab · Face region comparison"}
