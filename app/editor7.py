"""Local text exchange for curve and time series editor dialogs."""
from pathlib import Path

LIMIT = 4 * 1024 * 1024
EXT = {'.dat', '.txt', '.tsv', '.csv', '.crv'}


def dispatch(studio, a):
    """The native picker, never a JS-supplied path, chooses a file."""
    op = a.get('op')
    if op == 'lid-report':
        # Optional LID outputs are isolated by main.prepare(). Only the chosen basename
        # survives the run, so do not persist a misleading destination directory.
        p = studio._ask('txt', 'SWMM LID', 'LID-report.txt')
        if not p:
            return None
        p = Path(p)
        if p.suffix.lower() != '.txt' or any(c in p.name for c in '";*?\r\n') or len(p.name.encode('utf8'))>255:
            raise ValueError('请使用有效的 .txt 文件名 / Choose a valid .txt name')
        if p.exists():
            raise ValueError('请选择未用文件名 / Choose a new filename')
        return p.name
    if op == 'series':
        p = studio._ask('dat txt tsv csv *', 'SWMM')
        return str(p) if p else None
    if op == 'read':
        p = studio._ask('dat txt tsv csv crv', 'SWMM')
        if not p:
            return None
        if p.suffix.lower() not in EXT:
            raise ValueError('请选文本数据文件 / Choose a text data file')
        with p.open('rb') as f:
            data = f.read(LIMIT + 1)
        if len(data) > LIMIT:
            raise ValueError('单个文件上限 4 MiB / File limit 4 MiB')
        for encoding in ('utf-8-sig', 'gb18030'):
            try:
                text = data.decode(encoding)
            except UnicodeError:
                continue
            if any(ord(ch) < 32 and ch not in '\r\n\t' for ch in text):
                break
            return text
        raise ValueError('请使用 UTF-8 或 GB18030 文本 / Use UTF-8 or GB18030 text')
    if op == 'write':
        text = a.get('text')
        if not isinstance(text, str) or not text.strip() or any(ord(x)<32 and x not in '\t\n\r' for x in text):
            raise ValueError('没有可写数据 / No valid data')
        body = text.encode('utf8')
        if len(body) > LIMIT:
            raise ValueError('单个文件上限 4 MiB / File limit 4 MiB')
        p = studio._ask('dat','SWMM','TimeSeries.dat' if a.get('series') is True else 'Curve.dat')
        if not p:
            return None
        if Path(p).suffix.lower() != '.dat':
            raise ValueError('请选择 .dat 数据文件 / Select a .dat file')
        try:
            with p.open('xb') as f:
                f.write(body)
        except FileExistsError:
            raise ValueError('请另选新文件名，不覆盖已有数据 / Choose a new file name to avoid overwriting existing data') from None
        return str(p)
    raise ValueError('不支持的文件操作 / Unknown file operation')
