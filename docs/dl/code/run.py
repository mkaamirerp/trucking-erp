import cv2 as c,numpy as np,json,time,sys
from PIL import Image,ImageOps
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
D=Path('/mnt/data/mixed_lab');files=json.loads((D/'files.json').read_text());c.setNumThreads(1)
# Hand-marked physical corners on contact sheets, evaluation only. No reference coordinates used in candidate generation or ranking.
refs=[[(14,170),(183,120),(216,241),(33,278)],[(310,25),(510,25),(518,355),(310,355)],[(692,39),(898,40),(896,169),(692,168)],[(959,119),(1105,141),(1094,238),(936,211)],[(1246,47),(1369,74),(1374,259),(1254,291)],[(44,468),(158,475),(159,653),(45,660)],[(315,466),(543,464),(543,612),(318,613)],[(637,480),(849,480),(849,614),(641,614)],[(945,404),(1155,402),(1134,519),(971,520)],[(1280,455),(1444,455),(1432,541),(1298,541)],[(9,47),(244,43),(225,186),(31,187)],[(333,130),(538,127),(528,245),(349,246)],[(652,224),(822,222),(850,345),(632,346)],[(968,180),(1125,178),(1147,274),(954,276)],[(1271,44),(1450,46),(1444,324),(1270,323)],[(40,419),(204,417),(202,678),(40,677)],[(338,396),(536,396),(501,634),(362,635)],[(689,477),(795,477),(819,646),(659,646)],[(942,465),(1168,464),(1166,609),(941,609)],[(1240,385),(1530,385),(1530,567),(1240,567)]]
def order(q):
 q=np.asarray(q,np.float32).reshape(4,2);cen=q.mean(0);return q[np.argsort(np.arctan2(q[:,1]-cen[1],q[:,0]-cen[0]))]
def iou(q,r):
 a=abs(c.contourArea(q));b=abs(c.contourArea(r));v,_=c.intersectConvexConvex(q,r);return float(v/max(a+b-v,1))
def geom(q,w,h):
 if not c.isContourConvex(q):return None
 lengths=np.linalg.norm(np.roll(q,-1,axis=0)-q,axis=1);m=(lengths+np.roll(lengths,2))/2;ratio=max(m[:2])/max(1,min(m[:2]));area=c.contourArea(q)/(w*h)
 if not (.035<area<=1.001 and 1.12<ratio<2.35 and min(lengths)>75):return None
 v=np.roll(q,-1,axis=0)-q;ang=np.abs(np.sum(v*np.roll(v,1,axis=0),axis=1)/(lengths*np.roll(lengths,1)))
 if max(ang)>.65:return None
 return ratio,area,float(np.mean(ang))
def generate(a):
 h,w=a.shape[:2];gray=c.cvtColor(a,c.COLOR_BGR2GRAY);lab=c.cvtColor(a,c.COLOR_BGR2LAB);hsv=c.cvtColor(a,c.COLOR_BGR2HSV);ys=[gray,lab[:,:,1],lab[:,:,2],hsv[:,:,1]];out=[]
 def add(mask,name):
  cs,_=c.findContours(mask,c.RETR_LIST,c.CHAIN_APPROX_SIMPLE)
  for cc in sorted(cs,key=c.contourArea,reverse=True)[:8]:
   if c.contourArea(cc)<.025*w*h:break
   for contour in [cc,c.convexHull(cc)]:
    per=c.arcLength(contour,True)
    for ep in [.012,.02,.035,.05]:
     pp=c.approxPolyDP(contour,ep*per,True)
     if len(pp)==4:
      q=order(pp);g=geom(q,w,h)
      if g and not any(iou(q,old[0])>.985 for old in out):out.append((q,name))
      break
   if c.contourArea(cc)>.08*w*h:
    q=order(c.boxPoints(c.minAreaRect(cc)));g=geom(q,w,h)
    if g and not any(iou(q,old[0])>.985 for old in out):out.append((q,name+' box'))
 for j,y in enumerate(ys):
  for k in [5,15,31]:
   b=c.GaussianBlur(y,(k,k),0);_,m=c.threshold(b,0,255,c.THRESH_BINARY+c.THRESH_OTSU)
   for inv in [False,True]:
    mm=255-m if inv else m
    for sz in [9,25]:
     ker=c.getStructuringElement(c.MORPH_ELLIPSE,(sz,sz));z=c.morphologyEx(mm,c.MORPH_CLOSE,ker);z=c.morphologyEx(z,c.MORPH_OPEN,c.getStructuringElement(c.MORPH_ELLIPSE,(5,5)));add(z,f'otsu{j}/{k}/{sz}/{inv}')
  for k in [5,11,21]:
   b=c.GaussianBlur(y,(k,k),0)
   for lo,hi in [(10,30),(25,75),(50,150)]:
    z=c.Canny(b,lo,hi);z=c.morphologyEx(z,c.MORPH_CLOSE,np.ones((9,9),np.uint8));add(z,f'edge{j}/{k}/{lo}')
 for bs in [31,81,151]:
  for sign in [c.THRESH_BINARY,c.THRESH_BINARY_INV]:
   z=c.adaptiveThreshold(gray,255,c.ADAPTIVE_THRESH_GAUSSIAN_C,sign,bs,5);z=c.morphologyEx(z,c.MORPH_CLOSE,np.ones((21,21),np.uint8));add(z,f'adaptive/{bs}/{sign}')
 if abs(max(w,h)/min(w,h)-1.586)<.05:out.append((order([[0,0],[w-1,0],[w-1,h-1],[0,h-1]]),'full-frame'))
 return out,lab

def samples(lab,q,dist):
 cen=q.mean(0);A=q;B=np.roll(q,-1,axis=0);v=B-A;norm=np.stack([-v[:,1],v[:,0]],axis=1)/np.linalg.norm(v,axis=1)[:,None];mid=(A+B)/2;norm*=np.sign(np.sum((cen-mid)*norm,axis=1))[:,None];t=np.linspace(.06,.94,100);P=A[:,None,:]+v[:,None,:]*t[None,:,None];X=P[:,:,None,:]+norm[:,None,None,:]*np.array(dist)[None,None,:,None];h,w=lab.shape[:2];valid=(X[...,0]>=0)&(X[...,0]<w-1)&(X[...,1]>=0)&(X[...,1]<h-1);val=c.remap(lab,X[...,0].reshape(4,-1).astype(np.float32),X[...,1].reshape(4,-1).astype(np.float32),c.INTER_LINEAR,borderMode=c.BORDER_REPLICATE).reshape(4,100,len(dist),3).astype(np.float32);return val,valid

def score(lab,q):
 h,w=lab.shape[:2];g=geom(q,w,h)
 if g is None:return -1,[]
 ratio,area,ang=g
 if area>.97 and abs(ratio-1.586)<.05:return 55,[0]*4
 z,valid=samples(lab,q,[-24,-14,-7,-3,3,7,14,24]);weights=np.array([.65,1,1]);d=np.linalg.norm((z[:,:,4:,:]-z[:,:,:4,:][:,:,::-1,:])*weights,axis=3);near=np.mean(d[:,:,:2],axis=2);far=np.mean(d[:,:,2:],axis=2);edge=np.percentile(near,35,axis=1);surface=np.percentile(far,40,axis=1);med=np.median(z[:,:,4:,:],axis=(1,2))-np.median(z[:,:,:4,:],axis=(1,2));consistent=np.linalg.norm(med*weights,axis=1);e=.45*edge+.30*surface+.25*consistent;coverage=valid.mean(axis=(1,2));e*=np.clip(coverage*1.5,0,1);s=.5*np.mean(e)+.30*np.percentile(e,25)+.20*np.min(e)-5*abs(np.log(ratio/1.586))-3*ang
 return float(s),e.tolist()
def cross(u,v):return u[0]*v[1]-u[1]*v[0]
def refine(lab,q):
 cen=q.mean(0);ls=[]
 for a,b in zip(q,np.roll(q,-1,axis=0)):
  v=b-a;length=np.linalg.norm(v);t=v/length;n=np.array([-t[1],t[0]]);n*=np.sign(np.dot(n,cen-(a+b)/2));p=a+np.linspace(.10,.90,90)[:,None]*v;offsets=np.arange(-24,25,2);x=p[:,None,:]+offsets[None,:,None]*n
  def vals(x):return c.remap(lab,x[:,:,0].astype(np.float32),x[:,:,1].astype(np.float32),c.INTER_LINEAR,borderMode=c.BORDER_REPLICATE).astype(np.float32)
  d=np.linalg.norm((vals(x+4*n)-vals(x-4*n))*np.array([.65,1,1]),axis=2);s=np.percentile(d,35,axis=0)-.055*abs(offsets);off=offsets[np.argmax(s)];ls.append((a+off*n,v))
 pts=[]
 for i in range(4):
  a,u=ls[i-1];b,v=ls[i];den=cross(u,v)
  if abs(den)<1e-5:return q
  pts.append(a+cross(b-a,v)/den*u)
 return order(pts)

def run(i):
 start=time.monotonic();orig=np.array(ImageOps.exif_transpose(Image.open(files[i])).convert('RGB'))[:,:,::-1].copy();H,W=orig.shape[:2];s=min(1,1544/max(H,W));a=c.resize(orig,(int(W*s),int(H*s)),interpolation=c.INTER_AREA);a=c.imdecode(c.imencode('.jpg',a)[1],1);h,w=a.shape[:2];ts=min(290/W,330/H);ref=np.array(refs[i],np.float32)-[310*(i%5),25+360*((i%10)//5)];ref=order(ref/ts*s);ref[:,0]=np.clip(ref[:,0],0,w-1);ref[:,1]=np.clip(ref[:,1],0,h-1)
 cand,lab=generate(a);rank=sorted([(score(lab,q)[0],q,name) for q,name in cand],key=lambda x:-x[0]);new=rank[:]
 for sc,q,n in rank[:15]:
  r=refine(lab,q);g=geom(r,w,h)
  if g and np.min(r)>=-5 and r[:,0].max()<w+5 and r[:,1].max()<h+5:new.append((score(lab,r)[0],r,n+' refined'))
 new.sort(key=lambda x:-x[0]);oracle=max(new,key=lambda x:iou(x[1],ref)) if new else None
 row={'i':i,'candidates':len(cand),'seconds':round(time.monotonic()-start,2),'top':[],'oracle_iou':round(iou(oracle[1],ref),4) if oracle else None}
 for sc,q,n in new[:5]:row['top'].append({'score':round(sc,2),'iou':round(iou(q,ref),4),'method':n,'corners':q.tolist()})
 if new:
  q=new[0][1];vis=a.copy();c.polylines(vis,[np.round(ref).astype(np.int32)],True,(0,255,0),4);c.polylines(vis,[np.round(q).astype(np.int32)],True,(0,0,255),4);c.imwrite(str(D/f'edges_{i}.jpg'),vis)
  q=np.roll(q,-np.argmin(q.sum(1)),axis=0);ls=np.linalg.norm(np.roll(q,-1,axis=0)-q,axis=1);ow,oh=(1000,631) if (ls[0]+ls[2])>(ls[1]+ls[3]) else (631,1000);dst=np.float32([[0,0],[ow-1,0],[ow-1,oh-1],[0,oh-1]]);p=q*np.array([W/w,H/h],np.float32);warp=c.warpPerspective(orig,c.getPerspectiveTransform(p,dst),(ow,oh));c.imwrite(str(D/f'crop_{i}.jpg'),warp)
 print(i,row['oracle_iou'],[(x['iou'],x['score'],x['method']) for x in row['top'][:2]],row['seconds'],flush=True);return row
if __name__=='__main__':
 inds=list(map(int,sys.argv[1:])) or list(range(len(files)))
 with ProcessPoolExecutor(max_workers=4) as ex:
  rows=list(ex.map(run,inds))
 (D/('results_'+str(inds[0])+'.json')).write_text(json.dumps(rows,indent=2))
