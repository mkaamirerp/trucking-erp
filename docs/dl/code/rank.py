from run import *
import itertools

def features(lab,q):
 h,w=lab.shape[:2];ratio,area,ang=geom(q,w,h);z,valid=samples(lab,q,[-44,-30,-20,-12,-6,-3,3,6,12,20,30,44]);
 # local averaged samples, prevent thin printed lines dominating contrast
 i=z[:,:,6:,:];o=z[:,:,:6,:];iwide=i[:,:,2:,:].mean(2);owide=o[:,:,:4,:].mean(2)
 delta=(iwide-owide).reshape(4,10,10,3).mean(2);d=delta.mean(1);wgt=np.array([.45,1.5,1.5]);
 seg=np.linalg.norm(delta*wgt,axis=2);med=np.linalg.norm(d*wgt,axis=1);cons=np.linalg.norm(d*wgt,axis=1)/(np.mean(seg,axis=1)+.1);ch=np.linalg.norm(delta[:,:,1:],axis=2);lum=np.abs(delta[:,:,0]);
 # narrow edge alignment; if a printed line has similar surfaces on both sides, broad step falls
 near=np.linalg.norm((i[:,:,:2,:].mean(2)-o[:,:,-2:,:].mean(2))*np.array([.5,1,1]),axis=2);near=np.percentile(near,35,axis=1)
 contrast=.6*np.percentile(seg,40,axis=1)+.4*med;coverage=valid.mean(axis=(1,2));contrast*=np.clip(coverage*1.5,0,1)
 # global chromatic contrast of the strips (card vs grey surroundings)
 ic=np.linalg.norm(iwide[:,:,1:]-128,axis=2);oc=np.linalg.norm(owide[:,:,1:]-128,axis=2)
 satdiff=np.median(ic-oc,axis=1);bg=np.median(oc,axis=1)
 def agg(e):return [.5*np.mean(e)+.3*np.percentile(e,25)+.2*np.min(e),np.mean(e),np.min(e)]
 f={'ratio':ratio,'area':area,'angle':ang,'old':score(lab,q)[0],'wide':agg(contrast)[0],'wide_mean':np.mean(contrast),'cons':np.mean(cons),'near':agg(near)[0],'satdiff':np.mean(satdiff),'chroma':agg(np.percentile(ch,40,axis=1))[0],'lum':agg(np.percentile(lum,40,axis=1))[0],'bg':np.mean(bg),'coverage':np.min(coverage)}
 return {k:float(v) for k,v in f.items()}
def get(i):
 start=time.monotonic();orig=np.array(ImageOps.exif_transpose(Image.open(files[i])).convert('RGB'))[:,:,::-1].copy();H,W=orig.shape[:2];s=min(1,1544/max(H,W));a=c.resize(orig,(int(W*s),int(H*s)),interpolation=c.INTER_AREA);a=c.imdecode(c.imencode('.jpg',a)[1],1);h,w=a.shape[:2];ts=min(290/W,330/H);ref=np.array(refs[i],np.float32)-[310*(i%5),25+360*((i%10)//5)];ref=order(ref/ts*s);ref[:,0]=np.clip(ref[:,0],0,w-1);ref[:,1]=np.clip(ref[:,1],0,h-1)
 cand,lab=generate(a);rows=[]
 for q,n in cand:
  for p,m in [(q,n),(refine(lab,q),n+' refined')]:
   if geom(p,w,h) is None or np.min(p)<-5 or p[:,0].max()>w+5 or p[:,1].max()>h+5:continue
   if m=='full-frame refined':continue
   f=features(lab,p);rows.append(dict(q=p.tolist(),name=m,iou=iou(p,ref),**f))
 (D/f'candidates_{i}.json').write_text(json.dumps(rows));print(i,len(rows),round(max([r['iou'] for r in rows],default=0),3),round(time.monotonic()-start,2),flush=True)
if __name__=='__main__':
 with ProcessPoolExecutor(max_workers=4) as ex:list(ex.map(get,range(len(files))))
