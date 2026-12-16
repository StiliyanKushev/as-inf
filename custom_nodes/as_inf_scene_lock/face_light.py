"""Small, reversible post-render adjustment for a single synthetic head.

Use the new, generated scene as a lighting guide. Reproject only its measurements.
No guide texture, landmarks or facial content are copied into the output.
"""
from pathlib import Path
import hashlib

PARSER="resnet18_v2.onnx"
PARSER_SHA="e2be78c67f667d59d2ab4a21071b00954824c4c3b329dd92593afd319dd70a16"
MODES=("off","even","directional")


def head(image,detector):
    import cv2 as cv
    height,width=image.shape[:2]
    for w in (512,896):
        size=w,round(height*w/width)
        detector.setInputSize(size)
        _,res=detector.detect(cv.resize(image,size,interpolation=cv.INTER_AREA))
        if res is None:
            continue
        res[:,:14]*=width/w
        boxes=sorted([f for f in res if f[2]>=.052*width and f[3]>=.05*height
                      and .14*width<=f[0]+f[2]/2<=.86*width and f[1]+f[3]/2<=.68*height],
                     key=lambda a:float(a[2]*a[3]),reverse=True)
        if boxes:
            if len(boxes)>1 and boxes[1][2]*boxes[1][3]>.62*boxes[0][2]*boxes[0][3]:
                raise ValueError("More than one large face")
            return boxes[0].copy()
    raise ValueError("Need one clear foreground face")


def skin(image,face,parser):
    """Parse the same square around each head, excluding eyes, frames and lips."""
    import numpy as np
    import cv2 as cv
    x,y,w,h=face[:4]
    if min(w,h)<64:
        raise ValueError("Face too small for skin measurement")
    side=round(2*max(w,h))
    x0=round(x+w/2-side/2)
    y0=round(y+.45*h-side/2)
    x1=x0+side
    y1=y0+side
    rows,cols=image.shape[:2]
    left,top=max(0,x0),max(0,y0)
    part=image[top:min(rows,y1),left:min(cols,x1)]
    if not part.size:
        raise ValueError("No visible face area")
    patch=cv.copyMakeBorder(part,top-y0,max(0,y1-rows),left-x0,max(0,x1-cols),
                            cv.BORDER_REFLECT_101)
    rgb=cv.resize(patch,(512,512),interpolation=cv.INTER_LINEAR)[:,:,::-1].astype(np.float32)/255
    rgb-=np.array([.485,.456,.406],np.float32)
    rgb/=np.array([.229,.224,.225],np.float32)
    parser.setInput(np.ascontiguousarray(rgb.transpose(2,0,1)[None]))
    logits=parser.forward()
    if logits.shape!=(1,19,512,512):
        raise ValueError("Unexpected facial parser shape")
    labels=cv.resize(logits[0].argmax(axis=0).astype(np.uint8),
                     (side,side),interpolation=cv.INTER_NEAREST)
    labels=labels[top-y0:top-y0+part.shape[0],left-x0:left-x0+part.shape[1]]
    yy,xx=np.ogrid[top:top+part.shape[0],left:left+part.shape[1]]
    near=((xx-x-.5*w)/(.78*w))**2+((yy-y-.43*h)/(.79*h))**2<1.
    keep=np.zeros((rows,cols),np.uint8)
    keep[top:top+part.shape[0],left:left+part.shape[1]]=np.isin(labels,(1,10))&near
    return keep


def align(a,b):
    """Least squares similarity from the five landmarks in a to those in b."""
    import numpy as np
    x,y=(np.asarray(f[4:14],np.float64).reshape(5,2) for f in (a,b))
    def side(points):
        e=points[1]-points[0]
        if e@e<144:
            raise ValueError("Eyes too close for a stable measurement")
        return (points[2]-(points[1]+points[0])/2)@e/(e@e)
    move=(a[:2]-b[:2]+(a[2:4]-b[2:4])/2)/b[2:4]
    if np.linalg.norm(move)>.42 or abs(side(x)-side(y))>.23:
        raise ValueError("Position or head direction changed too far")
    ax,ay=x.mean(0),y.mean(0)
    u,s,vt=np.linalg.svd((x-ax).T@(y-ay))
    scale=s.sum()/np.sum((x-ax)**2)
    m=scale*(u@vt)
    err=np.sqrt(np.mean(np.sum(((x-ax)@m-(y-ay))**2,axis=1)))
    if np.linalg.det(m)<=0 or not .72<=scale<=1.38 or err>.052*b[3]:
        raise ValueError("Unreliable face alignment")
    return np.column_stack((m.T,ay-ax@m))


def fit_plane(coords,delta):
    """Robust plane of differences on common skin, centred on the face.

    Fit only three terms per channel. A local highlight, eye or fine wrinkle
    cannot be copied back. Separate residual weights for lightness and chroma.
    """
    import numpy as np
    P=np.column_stack((np.ones(len(coords)),coords))
    coeff=np.zeros((3,3))
    for k in range(3):
        vec=delta[:,k].astype(np.float64)
        beta=np.array([np.median(vec),0.,0.])
        for _ in range(4):
            residual=vec-P@beta
            cutoff=max(1.,1.5*np.median(np.abs(residual)))
            weights=np.minimum(1.,cutoff/np.maximum(np.abs(residual),1.e-6))
            weighted=P.T*weights
            reg=np.diag([0.,.012,.012])*weights.sum()
            beta=np.linalg.solve(weighted@P+reg,weighted@vec)
        coeff[:,k]=beta
    return coeff


def relight(guide,image,old,new,before,after,mode,exposure,tint):
    """Work at the edited image's sampling coordinates. Return exact off pixels."""
    import cv2 as cv
    import numpy as np
    if mode not in MODES or any(not 0<=z<=1 for z in (exposure,tint)):
        raise ValueError("Check face lighting method and strengths")
    if image.shape!=guide.shape or image.dtype!=np.uint8 or guide.dtype!=np.uint8:
        raise ValueError("Use two registered RGB frames at the same size")
    h,w=image.shape[:2]
    mask=np.zeros((h,w),np.float32)
    if mode=="off" or not (exposure or tint) or np.array_equal(guide,image):
        return image,mask,"Off"
    if before.shape!=(h,w) or after.shape!=(h,w):
        raise ValueError("Mismatched skin area")
    m=align(old,new)
    ys,xs=np.where(after)
    if len(ys)<400:
        raise ValueError("Skin area too small")
    x0,y0=max(0,xs.min()-1),max(0,ys.min()-1)
    sl=np.s_[y0:ys.max()+2,x0:xs.max()+2]
    edit=image[sl]
    area=after[sl].astype(np.uint8)
    outsize=(area.shape[1],area.shape[0])
    m[:,2]-=(x0,y0)
    source=cv.warpAffine(guide,m,outsize,flags=cv.INTER_LINEAR)
    overlap=cv.warpAffine(before,m,outsize,flags=cv.INTER_NEAREST)
    def lab(im):
        return cv.cvtColor(im.astype(np.float32)/255,cv.COLOR_BGR2LAB)
    a,b=lab(source),lab(edit)
    radius=max(1,round(.022*new[2]))
    inner=cv.erode(area*overlap,cv.getStructuringElement(cv.MORPH_ELLIPSE,(2*radius+1,)*2),
                   borderType=cv.BORDER_CONSTANT,borderValue=0)>0
    inner&=(a[:,:,0]>6)&(a[:,:,0]<97)&(b[:,:,0]>6)&(b[:,:,0]<97)
    n=inner.sum()
    if n<max(360,.12*new[2]*new[3]) or n<.22*len(ys):
        raise ValueError("Too little common skin")
    x,y,bw,bh=new[:4]
    yy,xx=np.indices(area.shape,dtype=np.float32)
    xx+=(float(x0)-float(x))
    yy+=(float(y0)-float(y))
    xx=xx/bw-.5
    yy=yy/bh-.5
    delta=a[inner]-b[inner]
    middle=np.median(delta,axis=0)
    if abs(middle[0])>24 or np.max(np.abs(middle[1:]))>16:
        raise ValueError("Large lighting or complexion difference")
    shift=np.broadcast_to(middle,b.shape)
    if mode=="directional":
        coords=np.column_stack((xx[inner],yy[inner]))
        if np.min(np.std(coords,axis=0))<.10:
            raise ValueError("Skin samples are too concentrated")
        c=fit_plane(coords,delta).astype(np.float32)
        slope=c[1]*xx[:,:,None]+c[2]*yy[:,:,None]
        span=np.array([6,4,4],np.float32)
        shift=c[0]+np.clip(slope,-span,span)
    cap=np.array([12,9,9],np.float32)
    shift=np.clip(shift,-cap,cap)*np.array([exposure,tint,tint],np.float32)
    # Transition *inside* the semantic support. Eyes, lips, hair and surroundings
    # stay exactly as they were. Only a smooth colour offset reaches the skin.
    dist=cv.distanceTransform(area,cv.DIST_L2,5)
    alpha=np.clip((dist-.75)/max(2.,.046*bw),0.,1.)
    alpha=alpha*alpha*(3-2*alpha)
    mask[sl]=alpha
    # Subtract the unmodified round trip so small corrections are not shifted
    # by OpenCV's Lab lookup-table quantisation. Keep texture in BGR.
    base=cv.cvtColor(b,cv.COLOR_LAB2BGR)
    tuned=cv.cvtColor((b+alpha[:,:,None]*shift).astype(np.float32),cv.COLOR_LAB2BGR)
    rgb=edit.astype(np.float32)+255*(tuned-base)
    output=image.copy()
    output[sl]=np.rint(rgb.clip(0,255)).astype(np.uint8)
    msg=f"{mode}, {n} pixels, median guide minus edit Lab {middle[0]:+.1f} {middle[1]:+.1f} {middle[2]:+.1f}"
    return output,mask,msg


class FaceLight:
    @classmethod
    def INPUT_TYPES(cls):
        strength=("FLOAT",{"min":0.,"max":1.,"step":.05,"default":.6})
        return {"required":{"scene":("IMAGE",),"edited":("IMAGE",),"mode":(list(MODES),),
                            "exposure":strength,"tint":strength}}
    RETURN_TYPES=("IMAGE","MASK","STRING")
    RETURN_NAMES=("image","skin_weight","status")
    CATEGORY="AlexLab"
    FUNCTION="apply"
    DESCRIPTION=("Compare a generated scene with its identity edit. Restore part of the "
                 "light and tint on the face. Both pictures must be at the same resolution.")

    def apply(self,scene,edited,mode,exposure,tint):
        import torch
        if not (scene.shape==edited.shape and scene.ndim==4 and
                scene.shape[0]==1 and scene.shape[-1]==3):
            raise ValueError("Use one scene and one edit of the same size")
        def skip(text):
            return edited,torch.zeros_like(edited[:,:,:,0],device="cpu"),text
        if mode not in MODES or any(not 0<=v<=1 for v in (exposure,tint)):
            raise ValueError("Invalid mode or strength")
        if mode=="off" or not (exposure or tint):
            return skip("Off")
        import numpy as np
        import cv2 as cv
        import folder_paths
        from .keep import weights
        def bgr(t):
            frame=t[0].detach().cpu().float()
            if not torch.isfinite(frame).all():
                raise ValueError("Check the input pixels")
            return frame.mul(255).round().clamp(0,255).byte().numpy()[:,:,::-1].copy()
        a,b=bgr(scene),bgr(edited)
        if np.array_equal(a,b):
            return skip("Same pixels")
        root=Path(folder_paths.models_dir)/"alexlab"
        path=root/PARSER
        if not path.is_file():
            raise FileNotFoundError(f"Install the verified {PARSER} in models/alexlab")
        with path.open("rb") as f:
            if hashlib.file_digest(f,"sha256").hexdigest()!=PARSER_SHA:
                raise ValueError("Unverified face parser")
        det=cv.FaceDetectorYN.create(weights(root/"face_detection_yunet_2023mar.onnx"),"",
                                     (512,512),.75)
        try:
            old,new=head(a,det),head(b,det)
            align(old,new)
            net=cv.dnn.readNetFromONNX(str(path))
            result,weight,status=relight(a,b,old,new,skin(a,old,net),skin(b,new,net),
                                         mode,exposure,tint)
        except ValueError as exc:
            return skip("Unchanged. "+str(exc))
        arr=torch.from_numpy(result[:,:,::-1].copy()).float()/255.
        patched=torch.where(torch.from_numpy(np.any(b!=result,axis=2))[:,:,None],
                            arr,edited[0].detach().cpu().float())
        return patched.unsqueeze(0).to(edited),torch.from_numpy(weight[None]),status
