"""SDR exposure study. Smooth the exposure map, never the RGB input.

The self-guided filter follows the scalar local linear approximation in
He, Sun & Tang, Guided Image Filtering (ECCV 2010). These levels approximate
a display rendition. They cannot recover the camera's scene radiance.
"""
import cv2 as cv
import numpy as np

from .edge import ramp


def smooth_guide(y,radius,regularization=7./255):
    """Self-guided box filter, radius in pixels, guide in [0,1]."""
    window=(radius*2+1,)*2
    def average(z):
        return cv.boxFilter(z,-1,window,normalize=True,borderType=cv.BORDER_REFLECT_101)
    mean=average(y)
    variance=np.maximum(0.,average(y*y)-mean*mean)
    a=variance/(variance+regularization**2)
    return (average(a)*y+average((1.-a)*mean)).clip(0,1)


def apply(rgb,mode="off",stops=.75,radius=9,mask=None):
    """Return display RGB and the fraction of the requested exposure applied."""
    if (rgb.ndim!=3 or rgb.shape[-1]!=3 or not rgb.size or
        rgb.dtype!=np.float32 or not np.isfinite(rgb).all()):
        raise ValueError("Supply finite RGB float32 images")
    if mode not in ("off","curve","guided") or not 0<=stops<=1 or not 1<=radius<=60:
        raise ValueError("Check shadow exposure controls")
    if mask is not None and (mask.shape!=rgb.shape[:2] or not np.isfinite(mask).all()):
        raise ValueError("A mask must match the image height and width")
    if mode=="off" or stops==0:
        return rgb.copy(),np.zeros(rgb.shape[:2],np.float32)

    srgb=np.clip(rgb,0.,1.)
    # Use one multiplier in linear RGB to avoid adjusting the hue of dark colours.
    lin=np.where(srgb<=.04045, srgb/12.92, ((srgb+.055)/1.055)**2.4)
    guide=cv.cvtColor(srgb,cv.COLOR_RGB2GRAY)
    if mode=="guided":
        guide=smooth_guide(guide,max(1,round(radius*rgb.shape[1]/1088)))
    weight=1.-ramp(guide,.19,.56)
    if mask is not None:
        weight*=np.clip(mask,0.,1.)
    # Limit new clipping in saturated darks, even for an isolated highlight.
    maximum=np.maximum(lin.max(axis=-1),1e-6)
    weight=np.clip(np.minimum(weight,-np.log2(maximum)/stops),0.,1.)
    lifted=lin*np.exp2(stops*weight)[:,:,None]
    result=np.where(lifted<=.0031308,12.92*lifted,1.055*lifted**(1/2.4)-.055)
    out=np.where(weight[:,:,None]>0.,np.maximum(result,srgb).clip(0,1),rgb)
    return out.astype(np.float32),weight.astype(np.float32)
