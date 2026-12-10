import struct
B=0x80
class Stf:
    def __init__(s,path):
        s.path=path; d=s.d=bytearray(open(path,'rb').read())
        s.dsize=struct.unpack_from('<I',d,8)[0]
        tp,tc=struct.unpack_from('<QQ',d,B)
        assert tc==1
        h=B+tp
        np_,nl,cp,cc,ep,ec=struct.unpack_from('<QQQQQQ',d,h)
        s.name=d[B+np_:B+np_+nl-1].decode()
        s.cols=[]
        for i in range(cc):
            p,l,t=struct.unpack_from('<QQQ',d,B+cp+24*i); s.cols.append((d[B+p:B+p+l-1].decode(),t))
        s.rows=[]  # (entry_off, [(fieldoff, ptr, len)])
        for i in range(ec):
            eo=B+ep+16*i
            rp,rc=struct.unpack_from('<QI',d,eo)
            fields=[]
            for j in range(rc):
                fo=B+rp+16*j
                p,l=struct.unpack_from('<I4xI',d,fo)
                fields.append((fo,p,l))
            s.rows.append((eo,fields))
    def get(s,p,l,wide):
        b=bytes(s.d[B+p:B+p+l])
        if wide: return b.decode('utf-16le').rstrip('\0')
        return b.rstrip(b'\0').decode('latin1')
    def table(s):
        out=[]
        for eo,f in s.rows:
            key=s.get(f[0][1],f[0][2],False)
            txt=s.get(f[1][1],f[1][2],True) if len(f)>1 and f[1][2] else None
            out.append((key,txt))
        return out
