"""Read a local gauge CSV. Keep INP, rainfall and solver output readers separate."""
def read_observed(path):
    limit=16*1024*1024
    with path.open('rb') as f:
        buf=f.read(limit+1)
    if len(buf)>limit:
        raise ValueError('实测记录超过 16 MiB，请拆分后再试 / Split the observations into files of at most 16 MiB')
    if buf.startswith((b'\xff\xfe\x00\x00', b'\x00\x00\xfe\xff')):
        choices=['utf-32']
    elif buf.startswith((b'\xff\xfe',b'\xfe\xff')):
        choices=['utf-16']
    elif buf.startswith(b'\xef\xbb\xbf'):
        choices=['utf-8-sig']
    else:
        choices=['utf-8','gb18030']
    for enc in choices:
        try:
            text=buf.decode(enc)
        except UnicodeDecodeError:continue
        if '\0' in text:break
        return text
    raise ValueError('无法读取实测文本，请另存为 UTF-8、带标记的 UTF-16 或 GB18030 / Resave as UTF-8, UTF-16 with BOM or GB18030')
