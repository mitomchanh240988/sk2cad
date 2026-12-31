#!/usr/bin/env python3
"""Dựng bản vẽ 2D (DXF + PDF) từ hình học SketchUp. Dùng: python build.py config.json"""
import json,sys,collections,time,unicodedata,re,os
import numpy as np
import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.textpath import TextPath
from matplotlib.backends.backend_pdf import PdfPages
import w2d

CFG=json.load(open(sys.argv[1],encoding='utf-8'))
base=os.path.dirname(os.path.abspath(sys.argv[1]))
rel=lambda p:os.path.join(base,p)
R=json.load(open(rel(CFG['faces']),encoding='utf-8'));R=R.get('result',R)
F=[]
for rec in R['faces'].split(';'):
    l,g=rec.split(':',1)
    F.append((R['layers'][int(l)],[np.array([v.split(',') for v in lp.split()],float) for lp in g.split('|')]))
MAP=collections.defaultdict(lambda:'A-DETL',CFG['layer_map'])
LEV=CFG['levels'];GROUND=CFG.get('ground_z',0)
DRAW_CENTER_X=CFG.get('draw_center_x',350)
# ---------- geometry
def clip(P,ax,val,sign):   # keep sign*(p[ax]-val)<=0
    out=[];n=len(P);d=sign*(P[:,ax]-val)
    if d.max()<=0:return P
    if d.min()>=0:return None
    for i in range(n):
        j=(i+1)%n
        if d[i]<=0: out.append(P[i])
        if (d[i]<0<d[j]) or (d[j]<0<d[i]): out.append(P[i]+(P[j]-P[i])*d[i]/(d[i]-d[j]))
    return np.array(out) if len(out)>2 else None
def cutsegs(loops,ax,val):
    pts=[]
    for P in loops:
        d=P[:,ax]-val+0.123;n=len(P)
        for i in range(n):
            j=(i+1)%n
            if d[i]*d[j]<0: pts.append(P[i]+(P[j]-P[i])*d[i]/(d[i]-d[j]))
    if len(pts)<2:return []
    Q=np.array(pts);k=np.argmax(np.ptp(Q,0));Q=Q[np.argsort(Q[:,k])]
    return [(Q[i],Q[i+1]) for i in range(0,len(Q)-1,2)]
def newell(P):
    Q=np.roll(P,-1,0);n=np.array([((P[:,1]-Q[:,1])*(P[:,2]+Q[:,2])).sum(),((P[:,2]-Q[:,2])*(P[:,0]+Q[:,0])).sum(),((P[:,0]-Q[:,0])*(P[:,1]+Q[:,1])).sum()])
    l=np.linalg.norm(n);return n/l if l>1e-6 else None
def merge(segs):
    G=collections.defaultdict(list)
    for a,b in segs:
        a=np.asarray(a,float);b=np.asarray(b,float);v=b-a;L=np.hypot(*v)
        if L<4:continue
        v/=L
        if v[0]<-1e-3 or (abs(v[0])<=1e-3 and v[1]<0):v=-v
        nrm=np.array([-v[1],v[0]]);off=a@nrm
        key=(round(np.arctan2(v[1],v[0])*400),round(off/6))
        t=sorted([a@v,b@v]);G[key].append((t[0],t[1],v,nrm*off))
    out=[]
    for g in G.values():
        g.sort(key=lambda s:s[0]);v,o=g[0][2],g[0][3];s,e=g[0][0],g[0][1]
        for t0,t1,_,_ in g[1:]:
            if t0<=e+12:e=max(e,t1)
            else:
                out.append((o+v*s,o+v*e));s,e=t0,t1
        out.append((o+v*s,o+v*e))
    return [(a,b) for a,b in out if np.hypot(*(b-a))>=25]
def view(U,V,D,cuts=(),section=None,res=10.0,win=None):
    """U,V,D: unit view axes; cuts: [(axis,val,sign)] half spaces kept; section=(axis,val) heavy cut."""
    M=np.array([U,V,D],float)
    faces=[];cut=collections.defaultdict(list)
    for layer,loops in F:
        if section:
            for a,b in cutsegs(loops,*section):
                pa,pb=(M@a)[:2],(M@b)[:2];cut[MAP[layer]].append((pa,pb))
        ls=loops
        for ax,val,sg in cuts:
            ls=[q for q in (clip(P,ax,val,sg) for P in ls) if q is not None]
        if not ls:continue
        nw=newell(ls[0])
        if nw is None:continue
        faces.append((MAP[layer],nw,[P@M.T for P in ls],ls))
    allp=np.vstack([f[2][0] for f in faces]);lo=allp[:,:2].min(0)-50;hi=allp[:,:2].max(0)+50
    W,H=(np.ceil((hi-lo)/res)).astype(int)+2
    Z=np.full((H,W),-1e9,np.float32)
    for layer,nw,pl,_ in faces:
        n=M@nw
        if abs(n[2])<0.02:continue
        p0=pl[0][0];ga=-n[0]/n[2];gb=-n[1]/n[2]
        E0=[];E1=[]
        for P in pl:
            q=(P[:,:2]-lo)/res;E0.append(q);E1.append(np.roll(q,-1,0))
        a=np.vstack(E0);b=np.vstack(E1)
        ys=max(int(np.ceil(a[:,1].min()-.5)),0);ye=min(int(np.floor(a[:,1].max()-.5)),H-1)
        if ye<ys:continue
        A=a.tolist();B=b.tolist();edges=[(x0,y0,x1,y1) for (x0,y0),(x1,y1) in zip(A,B) if y0!=y1]
        for r in range(ys,ye+1):
            y=r+.5
            xs=sorted(x0+(y-y0)*(x1-x0)/(y1-y0) for x0,y0,x1,y1 in edges if (y0<=y)!=(y1<=y))
            for k in range(0,len(xs)-1,2):
                c0=int(np.ceil(xs[k]-.5));c1=int(np.floor(xs[k+1]-.5))+1
                if c1<=c0:continue
                X=lo[0]+(np.arange(c0,c1)+.5)*res;Y=lo[1]+y*res
                z=p0[2]+ga*(X-p0[0])+gb*(Y-p0[1])
                seg=Z[r,c0:c1];np.maximum(seg,z,out=seg,casting='unsafe')
    Zm=Z.copy()
    for dy in(-1,0,1):
        for dx in(-1,0,1): np.minimum(Zm,np.roll(np.roll(Z,dy,0),dx,1),out=Zm)
    E=collections.defaultdict(list)
    for layer,nw,pl,ls in faces:
        for P,P3 in zip(pl,ls):
            for i in range(len(P)):
                j=(i+1)%len(P)
                k=tuple(sorted([tuple(np.round(P3[i]/3).astype(int)),tuple(np.round(P3[j]/3).astype(int))]))
                E[k].append((nw,layer,P[i],P[j],P3[i],P3[j]))
    proj=collections.defaultdict(list)
    for g in E.values():
        if len(g)>1 and all(abs(g[0][0]@h[0])>0.999 for h in g[1:]):continue
        nw,layer,a,b,a3,b3=g[0]
        if any(abs(a3[ax]-val)<1 and abs(b3[ax]-val)<1 for ax,val,sg in cuts):continue
        L=np.hypot(*(b[:2]-a[:2]))
        if L<8:continue
        n=max(int(L/res),2);t=(np.arange(n)+.5)/n
        S=a+np.outer(t,b-a);ix=((S[:,:2]-lo)/res).astype(int)
        vis=S[:,2]>=Zm[ix[:,1],ix[:,0]]-25
        i=0
        while i<n:
            if vis[i]:
                j=i
                while j+1<n and vis[j+1]:j+=1
                proj[layer].append((a[:2]+(b[:2]-a[:2])*i/n,a[:2]+(b[:2]-a[:2])*(j+1)/n));i=j+1
            else:i+=1
    return {k:merge(v) for k,v in proj.items()},{k:merge(v) for k,v in cut.items()}
# ---------- khung tên: chỉ giữ đường kẻ ô và tên mục
def load_frame(tb):
    if not tb or not tb.get('dwf'):
        W,H=771.0,403.0
        c=[np.array(p,float) for p in ((0,0),(W,0),(W,H),(0,H))]
        return list(zip(c,c[1:]+c[:1])),[],W,H
    lay,ents,ext=w2d.parse_dwf(rel(tb['dwf']))
    m=re.search(rb'\(\(([0-9.]+)',ext['Units'][0]);K=float(m.group(1))
    ids=[k for k,a in lay.items() if a==tb.get('layer','G-ANNO-TTLB')]
    tl=[];tt=[];allp=[]
    for v in ents:
        allp+=v.get('p',[])
        if v['layer'] not in ids:continue
        if v['k']=='pl': tl+=list(zip(v['p'],v['p'][1:]))
        elif v['k']=='text':tt.append(v)
    W,H=(max(p[i] for p in allp) for i in (0,1))
    col=tb.get('column_from',0.92)*W
    def box(a,b):
        if a[0]<=col and b[0]<=col:   # bỏ nét gạch chân tiêu đề bản vẽ cũ ở đáy tờ
            return not all(0.012*H<p[1]<0.039*H and 100<p[0]<col for p in (a,b))
        d=np.abs(np.subtract(a,b))
        if min(a[1],b[1])>0.915*H and max(d)<200 and max(a[0],b[0])<W-100: return False
        return min(d)<=1.5 and max(d)>=45
    tl=[(np.array(a)/K,np.array(b)/K) for a,b in tl if box(a,b)]
    tt.sort(key=lambda v:(-v['c'][1],v['c'][0]));runs=[]
    for v in tt:
        x,y=v['c'];h=v['font'].get('h',27)
        right=max(p[0] for p in v['b']) if 'b' in v else x+len(v['t'])*h*.5
        if runs and abs(runs[-1][1]-y)<3 and -6<x-runs[-1][3]<9: runs[-1][2]+=v['t'];runs[-1][3]=right
        else: runs.append([x,y,v['t'],right,h])
    norm=lambda t:re.sub(r'\s+','',unicodedata.normalize('NFC',t)).lower()
    out=[]
    for x,y,t,_,h in runs:
        for lb in tb.get('labels',[]):
            if norm(t).startswith(norm(lb)):
                if ':' in t: t=t[:t.index(':')+1]
                out.append((np.array([x,y])/K,t,h/K*0.72));break
    return tl,out,W/K,H/K
tl,title,PW,PH=load_frame(CFG.get('titleblock'))
# ---------- ghép tờ
def cropseg(a,b,w):
    x0,y0,x1,y1=w;d=b-a;t0,t1=0,1
    for p,q in ((-d[0],a[0]-x0),(d[0],x1-a[0]),(-d[1],a[1]-y0),(d[1],y1-a[1])):
        if p==0:
            if q<0:return None
        else:
            r=q/p
            if p<0:t0=max(t0,r)
            else:t1=min(t1,r)
    return (a+d*t0,a+d*t1) if t0<t1 else None
class Sheet:
    def __init__(s,no,name,sc): s.no,s.name,s.sc=no,name,sc;s.L=[];s.T=[];s.C=[]
    def line(s,l,a,b): s.L.append((l,np.asarray(a,float),np.asarray(b,float)))
    def text(s,l,p,t,h,al=0,rot=0): s.T.append((l,np.asarray(p,float),t,h,al,rot))
def chain(s,pos,names,fixed,horizontal,lo,hi,sc):
    def P(u,v): return (u,v) if horizontal else (v,u)
    for u,n in zip(pos,names):
        s.line('S-GRID',P(u,lo),P(u,hi))
        for c in (lo-4*sc,hi+4*sc):
            s.C.append(('S-GRID-IDEN',P(u,c),4*sc));s.text('S-GRID-IDEN',P(u,c-1.3*sc if horizontal else c),n,3*sc,1) if horizontal else s.text('S-GRID-IDEN',(c,u-1.3*sc),n,3*sc,1)
    for off,pp in ((fixed,pos),(fixed-7*sc,[pos[0],pos[-1]])):
        s.line('A-ANNO-DIMS',P(pp[0],off),P(pp[-1],off))
        for u in pp:
            s.line('A-ANNO-DIMS',P(u-1*sc,off-1*sc),P(u+1*sc,off+1*sc));s.line('A-ANNO-DIMS',P(u,off-2*sc),P(u,off+2*sc))
        for a,b in zip(pp,pp[1:]):
            if horizontal: s.text('A-ANNO-DIMS',((a+b)/2,off+1*sc),str(b-a),2.2*sc,1)
            else: s.text('A-ANNO-DIMS',(off-1*sc,(a+b)/2),str(b-a),2.2*sc,1,90)
def compose(s,geo,win,grid_x=None,grid_y=None,levels=False,ground=False):
    proj,cut=geo;sc=s.sc
    for suf,D in (('-NET-THAY',proj),('',cut)):
        for l,segs in D.items():
            for a,b in segs:
                c=cropseg(a,b,win)
                if c:s.line(l+suf,*c)
    x0,y0,x1,y1=win
    if grid_x:
        pos,nm=grid_x
        if levels:   # elevation / section: grid below
            for u,n in zip(pos,nm):
                s.line('S-GRID',(u,y0-14*sc),(u,y1));s.C.append(('S-GRID-IDEN',(u,y0-18*sc),4*sc));s.text('S-GRID-IDEN',(u,y0-19.3*sc),n,3*sc,1)
            q=sorted(pos);s.line('A-ANNO-DIMS',(q[0],y0-8*sc),(q[-1],y0-8*sc))
            for a,b in zip(q,q[1:]): s.text('A-ANNO-DIMS',((a+b)/2,y0-7*sc),str(abs(b-a)),2.2*sc,1)
            for u in q:s.line('A-ANNO-DIMS',(u-sc,y0-9*sc),(u+sc,y0-7*sc))
        else: chain(s,pos,nm,y0-8*sc,True,y0-18*sc,y1+4*sc,sc)
    if grid_y: chain(s,grid_y[0],grid_y[1],x0-8*sc,False,x0-18*sc,x1+4*sc,sc)
    if levels:
        for z,n in LEV:
            z=float(z)
            s.line('A-FLOR-LEVL',(x0-4*sc,z),(x1+26*sc,z))
            x=x1+10*sc;s.line('A-FLOR-LEVL',(x,z),(x-1.5*sc,z+2.2*sc));s.line('A-FLOR-LEVL',(x-1.5*sc,z+2.2*sc),(x+1.5*sc,z+2.2*sc));s.line('A-FLOR-LEVL',(x+1.5*sc,z+2.2*sc),(x,z))
            s.text('A-FLOR-LEVL',(x1+14*sc,z+.8*sc),n,2.2*sc)
    if ground: s.line('L-SITE',(x0-4*sc,GROUND),(x1+4*sc,GROUND))
    # template frame, centred on the drawing
    cu=(x0+x1)/2;cv=(y0+y1)/2
    off=np.array([cu,cv])-np.array([DRAW_CENTER_X,PH/2+18])*sc
    T=lambda p:off+np.asarray(p,float)*sc
    for a,b in tl:s.line('G-ANNO-TTLB',T(a),T(b))
    for p,t,h in title:s.text('G-ANNO-TTLB',T(p),t,h*sc)
    s.text('G-ANNO-TEXT',T((350,22)),s.name,5*sc,1)
    s.text('G-ANNO-TEXT',T((350,14)),'TỶ LỆ 1:%d'%sc,3*sc,1)
# ---------- DXF R12
COL={'A-WALL':2,'S-COLS':4,'S-BEAM':4,'A-ROOF':30,'A-DOOR':3,'S-STRS':6,'A-FLOR':8,'S-GRID':1,'S-GRID-IDEN':7,'A-ANNO-DIMS':3,'G-ANNO-TTLB':7,'G-ANNO-TEXT':7,'A-FLOR-LEVL':3,'L-SITE':7}
def uni(t): return ''.join(c if ord(c)<128 else '\\U+%04X'%ord(c) for c in t)
def dxf(s,path):
    o=[]
    def g(*a):
        for i in range(0,len(a),2):o.append('%s\n%s'%(a[i],a[i+1]))
    layers=sorted({l for l,*_ in s.L}|{t[0] for t in s.T}|{c[0] for c in s.C})
    g(0,'SECTION',2,'HEADER',9,'$ACADVER',1,'AC1009',9,'$LTSCALE',40,s.sc*0.5,0,'ENDSEC',0,'SECTION',2,'TABLES')
    g(0,'TABLE',2,'LTYPE',70,2,0,'LTYPE',2,'CONTINUOUS',70,0,3,'Solid',72,65,73,0,40,0.0,0,'LTYPE',2,'CENTER',70,0,3,'Center',72,65,73,4,40,20.0,49,12.0,49,-3.0,49,2.0,49,-3.0,0,'ENDTAB')
    g(0,'TABLE',2,'LAYER',70,len(layers))
    for l in layers: g(0,'LAYER',2,l,70,0,62,8 if l.endswith('NET-THAY') else COL.get(l,7),6,'CENTER' if l=='S-GRID' else 'CONTINUOUS')
    g(0,'ENDTAB',0,'TABLE',2,'STYLE',70,1,0,'STYLE',2,'STANDARD',70,0,40,0,41,1,50,0,71,0,42,2.5,3,'arial.ttf',4,'',0,'ENDTAB',0,'ENDSEC',0,'SECTION',2,'ENTITIES')
    for l,a,b in s.L:g(0,'LINE',8,l,10,'%.1f'%a[0],20,'%.1f'%a[1],11,'%.1f'%b[0],21,'%.1f'%b[1])
    for l,p,r in s.C:g(0,'CIRCLE',8,l,10,'%.1f'%p[0],20,'%.1f'%p[1],40,r)
    for l,p,t,h,al,rot in s.T:
        if not t:continue
        a=['0','TEXT']
        g(0,'TEXT',8,l,10,'%.1f'%p[0],20,'%.1f'%p[1],40,'%.1f'%h,1,uni(t),50,rot,41,0.8 if l=='G-ANNO-TTLB' else 1.0)
        if al:g(72,al,11,'%.1f'%p[0],21,'%.1f'%p[1])
    g(0,'ENDSEC',0,'EOF')
    open(path,'w',encoding='ascii').write('\n'.join(o)+'\n')
# ---------- preview
from matplotlib.font_manager import FontProperties
from matplotlib.transforms import Affine2D
from matplotlib.patches import PathPatch,Circle
import matplotlib.font_manager as fm
FP=FontProperties(family=['Liberation Sans','DejaVu Sans'])
def preview(s,pdf,png=None):
    fig=plt.figure(figsize=(PW/25.4,PH/25.4));ax=fig.add_axes([0,0,1,1]);ax.axis('off')
    groups=collections.defaultdict(list)
    for l,a,b in s.L:
        w=.9 if l in('A-WALL','S-COLS','S-BEAM','A-ROOF','S-STRS','A-FLOR','A-DOOR','A-GENM','A-FLOR-HRAL','A-CLNG') else .25
        groups[(w,'#888' if l=='S-GRID' else 'k','-.' if l=='S-GRID' else '-')].append((a,b))
    for (w,c,ls),v in groups.items():ax.add_collection(LineCollection(v,linewidths=w,colors=c,linestyles=ls))
    for l,p,r in s.C:ax.add_patch(Circle(p,r,fill=False,lw=.4))
    for l,p,t,h,al,rot in s.T:
        if not t.strip():continue
        tp=TextPath((0,0),t,size=h/0.73,prop=FP)
        w=tp.get_extents().width;sx=.8 if l=='G-ANNO-TTLB' else 1
        dx=-w*sx/2 if al==1 else 0
        ax.add_patch(PathPatch(tp,fc='k',lw=0,transform=Affine2D().scale(sx,1).translate(dx,0).rotate_deg(rot).translate(*p)+ax.transData))
    pts=np.array([q for l,a,b in s.L if l=='G-ANNO-TTLB' for q in(a,b)]);lo,hi=pts.min(0),pts.max(0)
    ax.set_xlim(lo[0]-3*s.sc,hi[0]+3*s.sc);ax.set_ylim(lo[1]-3*s.sc,hi[1]+3*s.sc);ax.set_aspect('equal')
    pdf.savefig(fig)
    if png:fig.savefig(png,dpi=75)
    plt.close(fig)
# ---------- các tờ bản vẽ
AXIS={'x':(1,0,0),'-x':(-1,0,0),'y':(0,1,0),'-y':(0,-1,0),'z':(0,0,1)}
def main():
    out=rel(CFG.get('out','out'));os.makedirs(out,exist_ok=True)
    pdf=PdfPages(os.path.join(out,'preview.pdf'))
    for sh in CFG['sheets']:
        U,V,D=(np.array(AXIS[a]) for a in sh['view'])
        cuts=[tuple(c) for c in sh.get('cuts',[])]
        sec=tuple(sh['section']) if 'section' in sh else None
        geo=view(U,V,D,cuts=cuts,section=sec,res=sh.get('res',10))
        kw={'win':tuple(sh['window']),'levels':sh.get('levels',False),'ground':sh.get('ground',False)}
        for key in ('grid_x','grid_y'):
            if key in sh:
                g=CFG['grids'][sh[key].lstrip('-')];sg=-1 if sh[key].startswith('-') else 1
                kw[key]=([sg*v for v in g['pos']],g['names'])
        s=Sheet(sh['no'],sh['name'],sh['scale']);compose(s,geo,**kw)
        dxf(s,os.path.join(out,sh['file']+'.dxf'));preview(s,pdf);print(sh['no'],len(s.L),flush=True)
    pdf.close()
if __name__=='__main__': main()
