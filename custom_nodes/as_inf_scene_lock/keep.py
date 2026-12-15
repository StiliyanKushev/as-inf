"""Keep a generated scene outside the union of two head silhouettes.

CPU only. Models are read from disk and checked before inference. No embeddings
or external services. Component and motion checks prefer a manual mask to
changing a different person in a crowd.
"""
from pathlib import Path
import hashlib

import cv2 as cv
import numpy as np


DIGESTS = {
    "face_detection_yunet_2023mar.onnx": "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
    "selfie_multiclass_256x256.onnx": "35ec1ecd9ee7f85073c99c00020b7f6751b69506eeacf683bc8665f6117f85b0",
}


def weights(path):
    path=Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"Install the verified AlexLab model {path.name} in models/alexlab")
    with path.open("rb") as f:
        digest=hashlib.sha256(f.read()).hexdigest()
    if digest!=DIGESTS[path.name]:
        raise ValueError(f"{path.name} differs from the pinned weights")
    return str(path)


class Foreground:
    """Find a single plausible head. The location check needs only the detector."""
    def __init__(self, models):
        detector=weights(Path(models)/"face_detection_yunet_2023mar.onnx")
        self.det = cv.FaceDetectorYN.create(detector, "", (544,680), .72)

    def locate(self, img, anchor=None):
        h,w=img.shape[:2]
        for width in (544,896):
            size=width,round(h*width/w)
            self.det.setInputSize(size)
            _,faces=self.det.detect(cv.resize(img,size,interpolation=cv.INTER_AREA))
            if faces is None:
                continue
            boxes=faces[:,:4]*w/width
            possible=[]
            for x,y,bw,bh in boxes:
                x,y,bw,bh=map(float,(x,y,bw,bh))
                cx,cy=x+bw/2,y+bh/2
                if not (.12*w<cx<.88*w and cy<.73*h and bw>.047*w and bh>.046*h):
                    continue
                rank=bw*bh
                if anchor is not None:
                    ax,ay,aw,ah=anchor
                    distance=np.hypot((cx-ax)/aw,(cy-ay)/ah)
                    if distance>.42 or not .63<bh/ah<1.6:
                        continue
                    rank=rank/(1+4*distance)
                possible.append((rank,(cx,cy,bw,bh)))
            possible.sort(reverse=True)
            if possible:
                if anchor is None and len(possible)>1 and possible[1][0]>.62*possible[0][0]:
                    raise ValueError("Two prominent subjects. Supply a manual head mask.")
                return possible[0][1]
        raise ValueError("Could not confirm a matching head position. Inspect the edit or supply a manual mask.")

    def area(self,img):
        """A square view around the eyes and head, always within the original photo."""
        cx,cy,bw,bh=self.locate(img)
        height,width=img.shape[:2]
        side=min(height,width,round(2.4*max(bw,bh)))
        x=int(np.clip(round(cx-side/2),0,width-side))
        y=int(np.clip(round(cy-.55*side),0,height-side))
        return x,y,side


class Heads(Foreground):
    def __init__(self, models):
        super().__init__(models)
        parser=weights(Path(models)/"selfie_multiclass_256x256.onnx")
        self.net = cv.dnn.readNetFromONNX(parser)

    def segment(self,img,box):
        h,w=img.shape[:2]
        cx,cy,bw,bh=box
        # The crop is only for the parser. The image editor sees the entire picture.
        r=2.15*bh
        xa,xb=max(0,round(cx-r)),min(w,round(cx+r))
        ya,yb=max(0,round(cy-1.42*bh)),min(h,round(cy+2.88*bh))
        patch=cv.resize(img[ya:yb,xa:xb,::-1],(256,256),interpolation=cv.INTER_LINEAR)
        self.net.setInput(patch[None].astype(np.float32)/255.)
        logits=self.net.forward()[0]
        if logits.shape!=(256,256,6):
            raise ValueError("Unexpected mask output shape")
        p=np.exp(logits-np.max(logits,axis=-1,keepdims=True))
        p/=p.sum(axis=-1,keepdims=True)
        yy,xx=np.mgrid[ya:yb,xa:xb]
        relx,rely=(xx-cx)/bw,(yy-cy)/bh
        # Hair and face skin. Accessories only count near the head.
        prob=cv.resize(p,(xb-xa,yb-ya),interpolation=cv.INTER_LINEAR)
        near=(np.abs(relx)<.79)&(np.abs(rely)<.56)
        head=(prob[:,:,1]+prob[:,:,3]+prob[:,:,5]*near)>.33
        head |= (relx/.43)**2+(rely/.42)**2<1
        head &= (np.abs(relx)<1.76)&(rely<2.66)
        selected=cv.morphologyEx(head.astype(np.uint8),cv.MORPH_CLOSE,disk(bw*.045))
        _,labels=cv.connectedComponents(selected)
        label=labels[round(cy)-ya,round(cx)-xa]
        mask=np.zeros((h,w),np.uint8)
        mask[ya:yb,xa:xb]=labels==label
        if not label or not .75<mask.sum()/(bw*bh)<9.:
            raise ValueError("Hair or face segmentation uncertain. Supply a manual head mask.")
        return mask

    def trace(self,base,edit):
        a=self.locate(base)
        b=self.locate(edit,a)
        old=self.segment(base,a)
        new=self.segment(edit,b)
        return old|new, a, b


def disk(radius):
    r=max(1,round(radius))
    return cv.getStructuringElement(cv.MORPH_ELLIPSE,(2*r+1,2*r+1))


def soften(mask,radius):
    """Make a compact transition outside the selected area with a finite extent."""
    m=(mask>0).astype(np.uint8)
    if not m.any() or m.all():
        raise ValueError("The mask must include the head and exclude the rest of the picture")
    if radius<=0:
        return m.astype(np.float32)
    d=cv.distanceTransform(1-m,cv.DIST_L2,5)
    x=np.clip(1.-d/radius,0.,1.)
    # Match the saved 8-bit matte, including the last sub-percent of opacity.
    # Otherwise a pixel may change even where SaveImage writes zero for its mask.
    return np.rint(255*x*x*(3-2*x)).astype(np.float32)/255


def bgr_lab(img):
    return cv.cvtColor(img.astype(np.float32)/255,cv.COLOR_BGR2LAB)


def context_shift(before,after,mask):
    """Estimate a Lab offset from unchanged surroundings. Reject gross mismatches.

    Use a handful of local quantiles to capture the difference between lit and
    shaded parts while ignoring single-pixel texture differences.
    """
    base=cv.GaussianBlur(before,(0,0),2)
    edit=cv.GaussianBlur(after,(0,0),2)
    good=(mask==0)&(edit[:,:,0]>6)&(edit[:,:,0]<98)
    delta=base-edit
    good &= (np.abs(delta[:,:,0])<27)&(np.abs(delta[:,:,1:]).max(axis=2)<19)
    rim=cv.dilate((mask>0).astype(np.uint8),disk(.055*mask.shape[1]))>0
    use=rim&good
    if use.sum()<200:
        use=good
    if use.sum()<200:
        raise ValueError("No matching surroundings for colour correction")
    offset=np.zeros_like(after)
    for i,limit in enumerate((16.,9.,9.)):
        changes=delta[:,:,i]
        mids,values=[],[]
        for L in range(10,100,20):
            ok=use&(np.abs(edit[:,:,0]-L)<14)
            if ok.sum()>=100:
                mids.append(L)
                values.append(np.clip(np.median(changes[ok]),-limit,limit))
        if mids:
            offset[:,:,i]=np.interp(after[:,:,0],mids,values)
    return offset


def composite(base,edit,alpha,context=0.):
    """All arrays use the base dimensions. Exact copy where alpha is zero."""
    if base.shape!=edit.shape or alpha.shape!=base.shape[:2]:
        raise ValueError("The scene, edit and mask must have the same size")
    if not np.isfinite(alpha).all() or alpha.min()<0 or alpha.max()>1:
        raise ValueError("Invalid opacity")
    if context:
        before,after=bgr_lab(base),bgr_lab(edit)
        matched=after+context*context_shift(before,after,alpha)
        edit=np.rint(cv.cvtColor(matched,cv.COLOR_LAB2BGR).clip(0,1)*255).astype(np.uint8)
    image=base.copy()
    active=alpha>0
    a=alpha[active,None]
    image[active]=np.rint(edit[active]*a+base[active]*(1.-a)).astype(np.uint8)
    return image


def fit_edit(base,edit):
    h,w=base.shape[:2]
    eh,ew=edit.shape[:2]
    if abs((w*eh)/(h*ew)-1)>.006:
        raise ValueError("Use edits and generated scenes with the same aspect ratio")
    if (h,w)==(eh,ew):
        return edit
    return cv.resize(edit,(w,h),interpolation=cv.INTER_CUBIC if ew<w else cv.INTER_AREA)
