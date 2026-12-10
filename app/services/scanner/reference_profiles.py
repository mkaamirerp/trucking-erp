"""Enhancement algorithms, copied unchanged from the owner-approved handover (branch scanner-profile-handover,
docs/dl/reference_profiles.py). Do not edit the functions. Input: rectified uint8 BGR."""
import cv2 as cv
import numpy as np

def document_v4(crop):
    h,w=crop.shape[:2]
    f=crop.astype('f')
    s=400/max(w,h)
    small=cv.resize(crop,None,fx=s,fy=s,interpolation=cv.INTER_AREA)
    bg=cv.morphologyEx(cv.medianBlur(small,5),cv.MORPH_CLOSE,cv.getStructuringElement(cv.MORPH_ELLIPSE,(17,17)))
    bg=cv.resize(cv.GaussianBlur(bg.astype('f'),(0,0),2),(w,h))
    deficit=np.maximum(1-f/np.maximum(bg,40),0)
    gray=cv.cvtColor(f,cv.COLOR_BGR2GRAY)
    local=cv.morphologyEx(gray,cv.MORPH_CLOSE,cv.getStructuringElement(cv.MORPH_ELLIPSE,(9,9)))-gray
    fine=np.clip((local-1.5)/12,0,1)
    strength=deficit.max(2)
    chroma=np.ptp(deficit,axis=2)
    mask=np.clip(np.maximum.reduce([(strength-.025)/.065,fine,chroma*15]),0,1)
    base=255*deficit*1.65*mask[:,:,None]
    boost=np.minimum(local*1.7,45)*fine
    return np.clip(255-base-boost[:,:,None],0,255).astype('uint8')

def dl_ontario_lighting(im):
    lab=cv.cvtColor(im,cv.COLOR_BGR2LAB)
    l=lab[:,:,0].astype(np.float32)
    small=cv.resize(l,(96,64),interpolation=cv.INTER_AREA)
    bg=cv.resize(cv.GaussianBlur(small,(0,0),8),(l.shape[1],l.shape[0]))
    gain=np.clip(np.median(bg)/np.maximum(bg,1),.88,1.15)
    lab[:,:,0]=np.clip(l*gain,0,255).astype(np.uint8)
    out=cv.cvtColor(lab,cv.COLOR_LAB2BGR)
    mask=(im.min(2)>=245)&(im.max(2)-im.min(2)<=10)
    out[mask]=im[mask]
    return out

def dl_usa_detail(im):
    y=cv.cvtColor(im,cv.COLOR_BGR2YCrCb)
    l=y[:,:,0].astype(np.float32)
    d=l-cv.GaussianBlur(l,(0,0),1.0)
    delta=np.clip(d*.35,-6,6)
    delta[np.abs(d)<2]=0
    y[:,:,0]=np.clip(l+delta,0,255).astype(np.uint8)
    return cv.cvtColor(y,cv.COLOR_YCrCb2BGR)
