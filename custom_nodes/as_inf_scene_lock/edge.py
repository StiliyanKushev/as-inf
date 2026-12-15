"""Small, optional post-render edge study. This is not a shadow segmenter.

Work in approximate display levels on the posting grid. Look for an isolated
medium-strength luminance transition, not alternating texture or a change
of hue. Keep RGB differences by applying the same small delta to each channel.
"""
from __future__ import annotations

import cv2 as cv
import numpy as np


def gaussian(x,sigma):
    return cv.GaussianBlur(x,(0,0),sigma,borderType=cv.BORDER_REFLECT_101)


def ramp(values,lo,hi):
    x=((values-lo)/(hi-lo)).clip(0,1)
    return x*x*(3-2*x)


def isolated(rgb,y,unit,relative=False):
    # The ratio between the magnitude of the local mean gradient and
    # the mean gradient magnitude decreases for corners and fine lines.
    def gradient(a):
        return [cv.Sobel(a,-1,i,1-i,ksize=3,scale=.125) for i in (0,1)]
    gx,gy=gradient(y)
    sigma=3.9*unit
    dx,dy=gaussian(gx,sigma),gaussian(gy,sigma)
    g=cv.magnitude(dx,dy)
    mean=gaussian(cv.magnitude(gx,gy),sigma)
    coherent=ramp(g/(mean+.01),.65,.87) if relative else ramp(g/(mean+.01),.68,.92)
    amplitude=g*sigma
    if relative:
        medium=ramp(amplitude,15.,20.)*(1-ramp(amplitude,30.,38.))
    else:
        medium=ramp(amplitude,6.,13.)*(1-ramp(amplitude,24.,39.))
    # Exclude strong colour discontinuities. The approximation deliberately
    # stays conservative on saturated clothes, signs and fine accessories.
    other=[]
    for k in (0,2):
        channel=rgb[:,:,k]-y
        # A sunlit brick can have a much larger red-minus-luma difference
        # than the shaded part of the same brick. Test the relative colour
        # separately, limiting the ratio near black.
        if relative:
            channel=channel*100./np.maximum(y,28.)
        a,b=gradient(gaussian(channel,sigma))
        other.append(cv.magnitude(a,b)*sigma)
    colour=1.-ramp(np.maximum(*other),4. if relative else 3.,10.)
    return gaussian((coherent*medium*colour).astype(np.float32),max(.4,.68*unit)).clip(0,1)


def adjust(img,mode="isolated",radius=.85,amount=1.,protect=None):
    if img.ndim!=3 or img.shape[2]!=3 or img.dtype!=np.uint8:
        raise ValueError("Supply RGB bytes")
    unit=img.shape[1]/1088.
    if mode not in ("isolated","relative","shade","global","off") or not .1<=radius<=2 or not 0<=amount<=1:
        raise ValueError("Invalid edge setting")
    if mode=="off" or amount==0:
        return img.copy(),np.zeros(img.shape[:2],np.float32)
    rgb=img.astype(np.float32)
    y=cv.cvtColor(rgb,cv.COLOR_RGB2GRAY)
    weight=isolated(rgb,y,unit,mode in ("relative","shade")) if mode!="global" else np.ones_like(y)
    if mode=="shade":
        # Restrict the edge response using surrounding tones. This reduces
        # spill on sunlit folds. It is not a mask of the actual cast shadow.
        local=gaussian(y,4.*unit)
        weight*=ramp(local,25.,55.)*(1-ramp(local,112.,151.))
    if protect is not None:
        if protect.shape!=y.shape or not np.isfinite(protect).all():
            raise ValueError("Invalid protection mask")
        weight*=1-np.clip(protect,0.,1.)
    weight*=amount
    delta=np.rint((gaussian(y,max(.1,radius*unit))-y)*weight)
    return np.clip(rgb+delta[:,:,None],0,255).astype(np.uint8),weight
