"""Image operations in RGB; overlays are never part of camera input."""
import cv2
import numpy as np
from PySide6.QtGui import QImage
cv2.setNumThreads(2)

def rgb(img):
    q=img.convertToFormat(QImage.Format_RGB888)
    return np.ndarray((q.height(),q.width(),3),np.uint8,buffer=q.constBits(),strides=(q.bytesPerLine(),3,1)).copy()

def picture(a):
    a=np.ascontiguousarray(a,dtype=np.uint8)
    h,w=a.shape[:2]
    return QImage(a.data,w,h,a.strides[0],QImage.Format_RGB888 if a.shape[2]==3 else QImage.Format_RGBA8888).copy()

def correct(img,vals,gains,mono,negative):
    bright,contrast,sat,sharp=vals
    if not(any(vals) or mono or negative or gains is not None):return img
    a=rgb(img)
    if gains is not None:a=cv2.transform(a,np.diag(gains).astype(np.float32))
    if mono or sat:
        gray=cv2.cvtColor(cv2.cvtColor(a,cv2.COLOR_RGB2GRAY),cv2.COLOR_GRAY2RGB)
        a=gray if mono else cv2.addWeighted(a,1+sat/100,gray,-sat/100,0)
    if sharp:a=cv2.addWeighted(a,1+sharp/50,cv2.GaussianBlur(a,(5,5),1.2),-sharp/50,0)
    if contrast or bright or negative:
        table=np.clip((np.arange(256)-128)*(1+contrast/100)+128+bright,0,255).astype(np.uint8)
        a=cv2.LUT(a,255-table if negative else table)
    return picture(a)

def balance(img,x,y):
    a=rgb(img)
    p=np.mean(a[max(0,y-4):y+5,max(0,x-4):x+5],axis=(0,1))
    if min(p)<10 or max(p)>253:raise ValueError('너무 어둡거나 밝습니다. 회색이나 흰색의 다른 부분을 선택하세요.')
    return np.clip(np.mean(p)/p,.4,2.5)

def focus(img):
    a=rgb(img)
    if max(a.shape)>900:a=cv2.resize(a,None,fx=900/max(a.shape),fy=900/max(a.shape),interpolation=cv2.INTER_AREA)
    gray=cv2.GaussianBlur(cv2.cvtColor(a,cv2.COLOR_RGB2GRAY),(3,3),0)
    edge=cv2.convertScaleAbs(cv2.Laplacian(gray,cv2.CV_16S,ksize=3))
    overlay=np.zeros((*gray.shape,4),np.uint8)
    overlay[edge>=55]=[75,255,135,175]
    return float(cv2.meanStdDev(edge)[1][0,0]),picture(overlay)

def merge(images,stack):
    # Fixed field of view; local contrast weighting for focus, uniform for noise.
    acc=weight=None
    for img in images:
        a=rgb(img)
        if acc is None:
            acc=np.zeros_like(a,dtype=np.float32)
            weight=np.zeros((*a.shape[:2],1),np.float32)
        if a.shape!=acc.shape:raise ValueError('모두 같은 크기와 방향의 사진을 선택하세요.')
        if stack:
            gray=cv2.GaussianBlur(cv2.cvtColor(a,cv2.COLOR_RGB2GRAY),(3,3),0)
            response=abs(cv2.Laplacian(gray,cv2.CV_32F,ksize=3))
            w=(1+cv2.GaussianBlur(response,(15,15),3)[:,:,None])**4
        else:w=1
        acc+=a*w
        weight+=w
    return picture(np.rint(acc/weight))
