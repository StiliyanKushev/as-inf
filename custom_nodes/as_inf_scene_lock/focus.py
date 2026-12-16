"""Small changes in focus behind one subject at posting size.

The entrance pupil control is a scale, not a reconstruction of EXIF data.
Keep the subject plane untouched. There is no portrait cutout. A distant
wall and a rail near the subject should receive different amounts.
"""
import math
from pathlib import Path


def plane(depth,box):
    """Approximate relative disparity, zero near the eyes, one in the distance."""
    import numpy as np
    if depth.ndim!=2 or not np.isfinite(depth).all():
        raise ValueError("Check the relative depth map")
    x,y,w,h=box
    rows,cols=depth.shape
    if (not all(math.isfinite(v) for v in box) or w<48 or h<48 or min(x,y)<0 or
            x+w>cols or y+h>rows):
        raise ValueError("Partially visible or small head")
    face=depth[round(y+.31*h):round(y+.60*h),round(x+.30*w):round(x+.70*w)]
    focus=float(np.median(face))
    span=focus-float(np.percentile(depth,2))
    if span<.12:
        raise ValueError("Insufficient depth behind the face")
    return (focus-depth)/span,focus,span


def spread(relative,head_width,pupil_mm):
    """Map the far end of the range to a disk using an assumed 150 mm head.

    A uniform disk of radius r has standard deviation r/2 on each axis.
    This is extra spread. A soft original already contains some of it.
    """
    import numpy as np
    if not (0<=pupil_mm<=4 and math.isfinite(head_width) and head_width>0):
        raise ValueError("Check pupil size and head width")
    strength=min(head_width*pupil_mm/600.,1.65*relative.shape[1]/1080.)
    # Suppress small depth variations near the face and nearby objects.
    behind=np.clip((relative-.14)/.86,0,1).astype(np.float32)
    return strength*behind,behind


def kernels(maximum):
    """Sampled circular footprints. Include subpixel settings by matching variance."""
    import cv2 as cv
    import numpy as np
    previous=0.
    for radius in (.72,1.12,1.64,2.25,2.95,3.8,5.,6.5,8.,10.,12.):
        n=math.ceil(radius)
        edge=2*n+1
        # Integrate the disk over the sensor pixel rather than sampling its centre.
        axis=(np.arange(edge*16)+.5)/16-edge/2
        disk=(axis[None,:]**2+axis[:,None]**2<=radius**2).astype(np.float32)
        kernel=cv.resize(disk,(edge,edge),interpolation=cv.INTER_AREA)
        kernel/=kernel.sum()
        v=float(np.sum(kernel*np.arange(-n,n+1)[None,:]**2))
        if v>previous:
            yield v,kernel
            if v>=maximum:
                return
            previous=v
    raise ValueError("Excessive spread")


def render(rgb,relative,head_width,pupil_mm):
    """Only sample the background at depth breaks. Exact pass-through at focus.

    The foreground retains its own original pixels. Normalizing each disk by
    valid support avoids introducing a dark fringe into a bright background.
    This cannot recover occluded scenery or individual wisps missed by depth.
    """
    import cv2 as cv
    import numpy as np
    if rgb.shape!=(*relative.shape,3) or not np.isfinite(relative).all():
        raise ValueError("Check depth dimensions")
    sd,behind=spread(relative,head_width,pupil_mm)
    target=sd**2
    maximum=float(target.max())
    if not maximum:
        return rgb,sd
    # An SDR approximation. No re-lighting, sharpening or added noise.
    light=np.square(rgb.astype(np.float32))
    result=light.copy()
    lower=light
    prev=0.
    for variance,kernel in kernels(maximum):
        # Exclude pixels in front of this plane. A gradual weight limits
        # sudden changes where the estimated depth rolls over a silhouette.
        middle=math.sqrt((prev+min(variance,maximum))*.5/maximum)
        support=np.clip((behind-.47*middle)/.16,0,1)
        packed=np.concatenate((light*support[...,None],support[...,None]),axis=2)
        dst=cv.filter2D(packed,-1,kernel,borderType=cv.BORDER_REFLECT_101)
        denom=dst[...,3:]
        upper=np.where(denom>.05,dst[...,:3]/np.maximum(.05,denom),lower)
        use=(target>prev)&(target<=variance)
        mix=((target[use]-prev)/(variance-prev))[:,None]
        result[use]=lower[use]+mix*(upper[use]-lower[use])
        prev,lower=variance,upper
    out=np.where((target>0)[...,None],np.sqrt(np.clip(result,0,1)),rgb)
    return out,sd


class Focus:
    CATEGORY="AlexLab"
    FUNCTION="apply"
    RETURN_TYPES=("IMAGE","MASK","STRING")
    RETURN_NAMES=("image","added_spread","status")
    DESCRIPTION=("Optional slight falloff behind one main subject. Start at zero. "
                 "The same apparent face size sets the same maximum change. "
                 "It adds to any existing softness. The mask shows extra spread in "
                 "units of two posting pixels. Ambiguous cases pass through unchanged.")

    @classmethod
    def INPUT_TYPES(cls):
        return {"required":{"image":("IMAGE",),
                            "pupil_mm":("FLOAT",{"default":0.,"min":0.,"max":4.,"step":.1})},
                "optional":{"near_white":("IMAGE",)}}

    def apply(self,image,pupil_mm,near_white=None):
        import torch
        if image.ndim!=4 or image.shape[-1]!=3 or len(image)!=1:
            raise ValueError("Use one RGB take at a time")
        rows,cols=image.shape[1:3]
        if min(rows,cols)<80 or max(rows,cols)>4320:
            raise ValueError("Use a regular photograph up to 4320 pixels per side")
        if not math.isfinite(pupil_mm) or not 0<=pupil_mm<=4:
            raise ValueError("Use an entrance pupil scale between 0 and 4 mm")

        def skip(msg):
            print("[AlexLab focus] "+msg)
            return image,torch.zeros((1,rows,cols),dtype=torch.float32),msg

        if pupil_mm==0:
            return skip("Off")
        import folder_paths
        from .depth import inverse_depth
        from .keep import Foreground
        model_dir=Path(folder_paths.models_dir)/"alexlab"
        loc=Foreground(model_dir)
        frame=image[0].detach().cpu().float()
        if not torch.isfinite(frame).all():
            raise ValueError("Check the RGB source")
        bgr=frame.mul(255).round().clamp(0,255).byte().numpy()[:,:,::-1].copy()
        try:
            cx,cy,w,h=loc.locate(bgr)
        except ValueError as exc:
            return skip("Unchanged. "+str(exc))
        if near_white is None:
            near_white=inverse_depth(frame,model_dir/"dpt")
        if near_white.shape!=image.shape:
            raise ValueError("Use a near-white map of this exact take at its output size")
        depth=near_white[0,:,:,0].detach().cpu().float().numpy()
        try:
            relative,_,span=plane(depth,(cx-w/2,cy-h/2,w,h))
        except ValueError as exc:
            return skip("Unchanged. "+str(exc))
        out,sd=render(frame.numpy(),relative,w,pupil_mm)
        status=(f"Face {w:.1f} px, depth span {span:.2f}, extra spread up to "
                f"{float(sd.max()):.2f} px per axis at {cols} px width")
        print("[AlexLab focus] "+status)
        return (torch.from_numpy(out).unsqueeze(0).to(image),
                torch.from_numpy(sd).unsqueeze(0).mul(540./cols).clamp(0,1),status)
