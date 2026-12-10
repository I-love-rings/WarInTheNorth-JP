import struct
class Sdf:
    def __init__(s, path):
        s.path=path; d=s.d=open(path,'rb').read()
        s.magic,s.ver,s.dsize,s.f0c,s.doff,s.f14=struct.unpack_from('<4sfIIII',d,0)
        z,s.toff,s.na,s.nb=struct.unpack_from('<QIII',d,s.doff)
        s.T=s.doff+s.toff; s.n=(len(d)-s.T)//4
        s.vals=list(struct.unpack_from(f'<{s.n}I',d,s.T))
    def kind(s,v):
        d=s.d; p=s.doff+v
        if v<0x40 or p>=s.T: return None
        if d[p:p+8]==b'\0'*8:
            e=d.find(b'\0',p+8)
            t=d[p+8:e]
            if e>p+8 and all(32<=c<127 for c in t): return ('A',t.decode())
            return None
        if p%2: return None
        e=p
        while e<s.T and d[e:e+2]!=b'\0\0': e+=2
        if e>=s.T: return None
        try: t=d[p:e].decode('utf-16le')
        except: return None
        return ('W',t)

LANGS=['English','French','German','Italian','Spanish','Portuguese','Russian','Polish','Korean','Japanese','Chinese']
def node(s,a): return struct.unpack_from('<IIII',s.d,a)
def keystr(s,i):
    if i>=len(s.vals): return None
    k=s.kind(s.vals[i]); return k[1] if k else None
def walk_records(s, stats=None):
    """yield (path, {lang: (vidx, text)}) for each node whose children are language-keyed leaves"""
    base=s.doff; out=[]
    lo=base+0x14; hi=s.doff+s.toff
    def rec(a, path, depth):
        h,t,v,c=node(s,a)
        if stats is not None: stats[t]=stats.get(t,0)+1
        if (t&0xff)==1:
            ch=[]
            for i in range(c):
                ca=a+v+16*i
                if not (lo<=ca<hi): raise ValueError('child oob %x'%ca)
                ch.append(ca)
            langs={}
            for ca in ch:
                hh,tt,vv,cc=node(s,ca)
                if tt&0x1000 and (tt&0xff)==0 and cc==1:
                    k=keystr(s,hh)
                    if k in LANGS:
                        kk=s.kind(s.vals[vv]); langs[k]=(vv, kk[1] if kk and kk[0]=='W' else None, s.vals[vv])
            key = keystr(s,h) if t&0x1000 else None
            p = path+[key if key else f'#{h:08x}']
            if langs: out.append((p, langs))
            for ca in ch: rec(ca, p, depth+1)
    rec(lo, [], 0)
    return out

def all_refs(s):
    """map table idx -> list of (node_addr, role) for all nodes"""
    refs={}
    lo=s.doff+0x14; hi=s.doff+s.toff
    seen=set()
    def rec(a):
        if a in seen: return
        seen.add(a)
        h,t,v,c=node(s,a)
        if t&0x1000: refs.setdefault(h,[]).append((a,'key',t))
        if (t&0xff)==1:
            for i in range(c): rec(a+v+16*i)
        else:
            for i in range(c): refs.setdefault(v+i,[]).append((a,'val',t))
    rec(lo)
    return refs
