from rank import *

def edgefit(lab,q):
 cen=q.mean(0); lines=[]
 for a,b in zip(q,np.roll(q,-1,axis=0)):
  v=b-a; L=np.linalg.norm(v);n=np.array([-v[1],v[0]])/L;n*=np.sign(np.dot(n,cen-(a+b)/2));t=np.linspace(.08,.92,80);p=a+t[:,None]*v; offsets=np.arange(-175,176,2,dtype=np.float32); x=p[:,None,:]+offsets[None,:,None]*n
  def vals(x):return c.remap(lab,x[:,:,0].astype(np.float32),x[:,:,1].astype(np.float32),c.INTER_LINEAR,borderMode=c.BORDER_REPLICATE).astype(np.float32)
  d=np.linalg.norm((vals(x+4*n)-vals(x-4*n))*[.65,1.4,1.4],axis=2); broad=np.linalg.norm((vals(x+13*n)-vals(x-13*n))*[.5,1.4,1.4],axis=2);d=.7*d+.3*broad
  ds=np.arange(-160,161,8);aa,bb=np.meshgrid(ds,ds);aa=aa.ravel();bb=bb.ravel();idx=np.clip(np.rint((aa[:,None]*(1-t)+bb[:,None]*t+175)/2).astype(int),0,len(offsets)-1);vls=d[np.arange(80)[None,:],idx];sc=np.percentile(vls,35,axis=1)*.65+np.mean(vls,axis=1)*.35-.045*(abs(aa)+abs(bb));k=np.argmax(sc);a2=a+aa[k]*n;b2=b+bb[k]*n;lines.append((a2,b2-a2))
 pts=[]
 for j in range(4):
  a,u=lines[j-1];b,v=lines[j];den=cross(u,v)
  if abs(den)<1e-5:return q
  pts.append(a+cross(b-a,v)/den*u)
 return order(pts)
def rankval(f):return (f['wide']+.4*f['near']+.15*f['old'])*f['area']**.5

def trial(i):
 orig=np.array(ImageOps.exif_transpose(Image.open(files[i])).convert('RGB'))[:,:,::-1].copy();H,W=orig.shape[:2];s=min(1,1544/max(H,W));a=c.resize(orig,(int(W*s),int(H*s)),interpolation=c.INTER_AREA);a=c.imdecode(c.imencode('.jpg',a)[1],1);h,w=a.shape[:2];lab=c.cvtColor(a,c.COLOR_BGR2LAB);ts=min(290/W,330/H);ref=order((np.array(refs[i],np.float32)-[310*(i%5),25+360*((i%10)//5)])/ts*s);ref[:,0]=np.clip(ref[:,0],0,w-1);ref[:,1]=np.clip(ref[:,1],0,h-1)
 rows=json.loads((D/'v2'/f'candidates_{i}.json').read_text());new=rows[:];top=sorted(rows,key=rankval,reverse=True)[:20]
 for r in top:
  p=edgefit(lab,np.float32(r['q']))
  if geom(p,w,h) and p.min()>=-5 and p[:,0].max()<w+5 and p[:,1].max()<h+5:
   f=features(lab,p);new.append(dict(q=p.tolist(),name=r['name']+' angular',iou=iou(p,ref),**f))
 new.sort(key=rankval,reverse=True);r=next((x for x in new if x['name']=='full-frame'),new[0]) if abs(max(w,h)/min(w,h)-1.586)<.03 else new[0];q=np.float32(r['q']);vis=a.copy();c.polylines(vis,[np.round(ref).astype(np.int32)],True,(0,255,0),3);c.polylines(vis,[np.round(q).astype(np.int32)],True,(0,0,255),3);out=D/'v3';out.mkdir(exist_ok=True);c.imwrite(str(out/f'edges_{i}.jpg'),vis);q=np.roll(q,-np.argmin(q.sum(1)),axis=0);ls=np.linalg.norm(np.roll(q,-1,axis=0)-q,axis=1);ow,oh=(1000,631) if ls[0]+ls[2]>ls[1]+ls[3] else (631,1000);p=q*np.array([W/w,H/h],np.float32);dst=np.float32([[0,0],[ow-1,0],[ow-1,oh-1],[0,oh-1]]);warp=c.warpPerspective(orig,c.getPerspectiveTransform(p,dst),(ow,oh));c.imwrite(str(out/f'crop_{i}.jpg'),warp);print(i,round(r['iou'],4),round(max(x['iou'] for x in new),4),r['name'],flush=True);(out/f'candidates_{i}.json').write_text(json.dumps(new));return dict(i=i,selected=r,oracle=max(x['iou'] for x in new))
if __name__=='__main__':
 with ProcessPoolExecutor(max_workers=4) as ex:rows=list(ex.map(trial,range(20)))
 (D/'v3'/'results.json').write_text(json.dumps(rows,indent=2))
