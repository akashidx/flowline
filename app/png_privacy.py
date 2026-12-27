"""Verify PNG chunks. Return a copy without text or EXIF metadata. No pixel changes.

Use without_paths(path.read_bytes()) before computing distribution file hashes.
The CLI only scans and reports aggregate counts; it never writes files.
"""
from pathlib import Path
from collections import Counter
import io,re,struct,sys,zlib
PNG=b'\x89PNG\r\n\x1a\n'
META=(b'tEXt',b'iTXt',b'zTXt',b'eXIf')
PATH=re.compile(rb'(?:[a-z]:[\\/]|file:[\\/]|[\\/](?:users|appdata|home|private[\\/]var)[\\/]|\\\\[^\\/\x00:]+\\)',re.I)

def pieces(fp):
    if fp.read(8)!=PNG:raise ValueError('PNG signature')
    first=True;pixels=False
    while True:
        h=fp.read(8)
        if len(h)!=8:raise ValueError('PNG truncated')
        n,kind=struct.unpack('>I4s',h)
        if n>2**31-1 or (first and (kind!=b'IHDR' or n!=13)) or (not first and kind==b'IHDR'):
            raise ValueError('PNG header')
        if kind==b'IDAT' and n:pixels=True
        first=False
        start=fp.tell()-8
        if kind in META:
            if n>16*1024**2:raise ValueError('Metadata too large')
            field=fp.read(n)
            if len(field)!=n:raise ValueError('Metadata truncated')
        else:
            fp.seek(n,1);field=None
        crc=fp.read(4)
        if len(crc)!=4 or (field is not None and struct.unpack('>I',crc)[0]!=zlib.crc32(kind+field)):
            raise ValueError('PNG checksum')
        yield kind,start,fp.tell(),field
        if kind==b'IEND':
            if not pixels or n or fp.read(1):raise ValueError('PNG missing pixels or trailing data')
            break

def without_paths(data):
    """Remove PNG text, Exif and timing metadata. Preserve other chunks byte for byte."""
    result=[PNG];view=memoryview(data)
    for kind,start,end,field in pieces(io.BytesIO(data)):
        if kind not in META and kind!=b'tIME':
            if zlib.crc32(view[start+4:end-4])!=struct.unpack_from('>I',data,end-4)[0]:
                raise ValueError('PNG checksum')
            result.append(view[start:end])
    return b''.join(result)

def fields(path):
    report=Counter()
    with (io.BytesIO(path) if isinstance(path,bytes) else Path(path).open('rb')) as fp:
        for kind,_,__,data in pieces(fp):
            if data is None:continue
            if kind in (b'zTXt',b'iTXt'):
                name,sep,remainder=data.partition(b'\0')
                if not sep:raise ValueError('Malformed text')
                if kind==b'zTXt':packed=True;raw=remainder[1:]
                else:
                    packed=remainder[0]==1
                    raw=remainder[2:].split(b'\0',2)[2]
                if packed:
                    dec=zlib.decompressobj();raw=dec.decompress(raw,16*1024**2)
                    if not dec.eof:raise ValueError('Text exceeds audit limit')
                data=name+b'\0'+raw
            if PATH.search(data.replace(b'\0',b'')):
                report['blender_file' if data.startswith(b'File\0')else'other']+=1
    return report

def scan(root):
    seen=hits=errors=0
    written=Counter()
    for p in sorted(root.rglob('*.png')):
        seen+=1
        try:
            result=fields(p)
            if result:hits+=1;written.update(result)
        except (ValueError,OSError,IndexError,zlib.error):errors+=1
    return dict(total=seen,flagged=hits,fields=dict(written),errors=errors)
if __name__=='__main__':
    print(scan(Path(sys.argv[1])))
