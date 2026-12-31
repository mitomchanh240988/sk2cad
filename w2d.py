"""Đọc tờ DWF (luồng W2D): layer, nét, chữ."""
import struct,re,collections,zipfile
def read_str(b,i):
    if b[i:i+1]==b'{':
        n=struct.unpack_from('<i',b,i+1)[0]; s=b[i+5:i+5+2*n].decode('utf-16le'); return s,i+5+2*n+1
    q=b[i:i+1]
    if q in (b"'",b'"'):
        j=i+1
        while b[j:j+1]!=q:
            if b[j]==92:j+=1
            j+=1
        return b[i+1:j].decode('latin1'),j+1
    m=re.compile(rb'[^\s()]*').match(b,i); return m.group().decode('latin1'),m.end()
def skip_paren(b,i):
    d=0
    while True:
        c=b[i]
        if c==40:d+=1;i+=1
        elif c==41:
            d-=1;i+=1
            if d==0:return i
        elif c in (39,34,123):
            if c==123:
                # unicode string
                _,i=read_str(b,i)
            else:_,i=read_str(b,i)
        else:i+=1
def parse_dwf(path):
    with zipfile.ZipFile(path) as z:
        name=[n for n in z.namelist() if n.lower().endswith('.w2d')][0]
        return parse(z.read(name))
def parse(b):
    i=0;x=y=0;layer=None;color=(0,0,0);lw=0;fill=False;vis=True;font={}
    layers={};ents=[];ext=collections.defaultdict(list)
    def u8():
        nonlocal i;v=b[i];i+=1;return v
    def rd(f):
        nonlocal i;v=struct.unpack_from('<'+f,b,i);i+=struct.calcsize('<'+f);return v if len(v)>1 else v[0]
    def cnt():
        n=u8()
        return n if n else rd('H')+256
    def pts(n,f):
        nonlocal x,y;out=[]
        for _ in range(n):
            dx,dy=rd(f+f);x+=dx;y+=dy;out.append((x,y))
        return out
    def add(k,**kw):
        ents.append(dict(k=k,layer=layer,color=color,lw=lw,fill=fill,vis=vis,**kw))
    while i<len(b):
        s=i;c=u8()
        if c in (32,9,10,13,0):continue
        if c==40:
            j=skip_paren(b,s);t=b[s:j];i=j
            m=re.match(rb'\((\w+)\s*',t);name=m.group(1).decode()
            if name=='Layer':
                mm=re.match(rb'\(Layer\s+(\d+)\s*',t);n=int(mm.group(1));layer=n
                k=s+mm.end()
                if b[k]!=41:
                    nm,_=read_str(b,k);layers[n]=nm
            else:ext[name].append(t)
            if name=='EndOfDWF':break
            continue
        if c==123:
            sz=rd('i');i+=sz;continue
        if c==0x0C:add('pl',p=pts(2,'h'))
        elif c==0x6C:add('pl',p=pts(2,'i'))
        elif c==0x10:add('pl',p=pts(cnt(),'h'))
        elif c==0x70:add('pl',p=pts(cnt(),'i'))
        elif c==0x14:add('tri',p=pts(cnt(),'h'))
        elif c==0x74:add('tri',p=pts(cnt(),'i'))
        elif c==0x12:
            p=pts(1,'h')[0];r=rd('H');add('circ',c=p,r=r,a=(0,65536))
        elif c==0x72:
            p=pts(1,'i')[0];r=rd('I');add('circ',c=p,r=r,a=(0,65536))
        elif c==0x92:
            p=pts(1,'i')[0];r=rd('I');a=rd('HH');add('circ',c=p,r=r,a=a)
        elif c==0x03:color=tuple(rd('BBBB')[:3])
        elif c==0x63:ci=u8();color=('idx',ci)
        elif c==0x17:lw=rd('i')
        elif c==0x46:fill=True
        elif c==0x66:fill=False
        elif c==0x56:vis=True
        elif c==0x76:vis=False
        elif c==0x4F:x,y=rd('ii')
        elif c==0xAC:layer=cnt()
        elif c==0xCC:cnt()
        elif c==0x53:rd('i')  # marker size
        elif c==0x73:rd('i')
        elif c==0x48:pass
        elif c==0x68:pass
        elif c==0x78:
            p=pts(1,'i')[0];t,i=read_str(b,i);add('text',c=p,t=t,font=dict(font))
        elif c==0x06:
            f=rd('H')
            if f&1: font['name'],i=read_str(b,i)
            for bit in (2,4,8,0x10):
                if f&bit:u8()
            if f&0x20:font['h']=rd('i')
            if f&0x40:font['rot']=rd('H')
            if f&0x80:font['w']=rd('H')
            if f&0x100:rd('H')
            if f&0x200:rd('H')
            if f&0x400:rd('i')
        elif c==0x18:
            p=pts(1,'i')[0];t,i=read_str(b,i)
            for _ in range(2):
                n=u8()
                if n==0:n=rd('H')+256
                i+=2*(n-1)
            bounds=pts(4,'i');u8_ = u8()
            if u8_>1:i+=2*(u8_-1)
            x,y=x,y
            add('text',c=p,t=t,font=dict(font),b=bounds)
        elif c==0x65:
            p=pts(1,'i')[0];mj,mn=rd('II');a0,a1,tl=rd('HHH');add('ell',c=p,r=mj,rn=mn,a=(a0,a1),tilt=tl)
        else:
            raise SystemExit(f'unknown opcode {c:#x} at {s}: {b[max(0,s-40):s]!r} | {b[s:s+40]!r} n={len(ents)}')
    return layers,ents,ext
