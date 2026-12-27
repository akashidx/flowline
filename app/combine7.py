"""Two SWMM 5.1 routing text interfaces -> a new USE INFLOWS file.

EPA SWMM 5.1 user manual pp.171-172 and solver v5.1.10 src/iface.c.
The engine consumes the node rows by position, not by the ID on each row.
Validate them before combining. No INP, binary output or hot start is edited.
"""
from array import array
from bisect import bisect_left
from datetime import datetime, timedelta
from hashlib import sha256
from io import BytesIO
from math import isfinite
from pathlib import Path
import re
import secrets

_MAX_FILE = 64 << 20
_MAX_VALUES = 2_500_000
_MAX_NODES = 50_000
_MAX_LINE = 1022  # Leave space for newline and C terminator, see iface.c.
_NUMBER = re.compile(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?')
_UINT = re.compile('[0-9]+')
_FLOW = {'CFS', 'GPM', 'MGD', 'CMS', 'LPS', 'MLD'}
_QUAL = {'MG/L', 'UG/L', '#/L'}
_EPOCH = datetime(1, 1, 1)
_UPPER = str.maketrans('abcdefghijklmnopqrstuvwxyz', 'ABCDEFGHIJKLMNOPQRSTUVWXYZ')


def _id(s):
    # The 5.1 reader compares byte IDs, without Unicode case folding.
    return s.translate(_UPPER)


_TOO_BIG = '文件过大，请缩短计算期或减少节点 / Reduce period or nodes (64 MiB, 2.5M values per file)'
_STALE = '所选文件有变，请重新选择 / Selection changed. Choose the files again.'
_NEW = '请使用未占用的新 .dat 文件名 / Choose a new, unused .dat filename.'


def _stamp(sec):
    return (_EPOCH + timedelta(seconds=sec)).isoformat(' ')


def _read(path):
    if not path.is_file():
        raise ValueError(_STALE)
    if path.stat().st_size > _MAX_FILE:
        raise ValueError(_TOO_BIG)
    with path.open('rb') as src:
        raw = src.read(_MAX_FILE + 1)
    if len(raw) > _MAX_FILE:
        raise ValueError(_TOO_BIG)
    return raw


class _Table:
    """Packed values in time, node, parameter order."""
    def __init__(self, path):
        self.path = path = Path(path)
        raw = _read(path)
        self.digest = sha256(raw).digest()
        self.line = 0
        try:
            self._parse(BytesIO(raw.removeprefix(b'\xef\xbb\xbf')))
        except UnicodeDecodeError:
            raise ValueError(f'{path.name} · {self.line}  请另存为 UTF-8 文本 / Save the file as UTF-8 text.') from None
        except ValueError as exc:
            raise ValueError(f'{path.name} · {self.line}  {exc}') from None

    def fail(self, msg):
        raise ValueError(msg)

    def _parse(self, src):
        def line(optional=False):
            b = src.readline(_MAX_LINE + 3)
            if optional and not b:
                return None
            self.line += 1
            if not b:
                self.fail('文件提前结束 / Unexpected end of file')
            b = b.removesuffix(b'\n').removesuffix(b'\r')
            if len(b) > _MAX_LINE or re.search(rb'[\x00-\x08\x0a-\x1f\x7f]', b):
                self.fail('行过长或并非接口文本 / Long line or non-text input')
            return b.decode('utf8').strip(' \t')

        def count(maximum):
            v = line().split()
            if not v or not _UINT.fullmatch(v[0]) or not 1 <= int(v[0]) <= maximum:
                self.fail('步长或计数不符合范围 / Invalid step or count')
            return int(v[0])

        def ident(name, seen):
            if not name or len(name.encode('utf8')) > 31 or re.search(r'[\s;"\[\]]', name):
                self.fail('名称须为单个标识符，最多 31 字节 / Use a single ID up to 31 bytes')
            if _id(name) in seen:
                self.fail('标识符重复 / Duplicate ID · ' + name)
            seen[_id(name)] = len(seen)

        if (line().split() or [''])[0].upper() != 'SWMM5':
            self.fail('需要 SWMM5 水力接口文本 / Expected a SWMM5 routing text file')
        self.title = line()
        self.step = count(2_147_483_647)
        self.params = []
        self.cols = {}
        for k in range(count(255)):
            r = line().split()
            if len(r) != 2 or (k == 0 and r[0].upper() != 'FLOW'):
                self.fail('首项须为 FLOW，每项均需名称和单位 / Start with FLOW and give each variable a unit')
            name, unit = r[0], r[1].upper()
            ident(name, self.cols)
            if unit not in (_FLOW if k == 0 else _QUAL):
                self.fail('无效的流量或浓度单位 / Invalid flow or concentration unit · ' + unit)
            self.params.append((name if k else 'FLOW', unit))
        self.nodes = []
        self.rows = {}
        for _ in range(count(_MAX_NODES)):
            node = line()
            ident(node, self.rows)
            self.nodes.append(node)
        line()  # The headings line may be blank.
        self.times = array('q')
        self.values = array('d')
        self.gaps = self.negative = False
        self.width = len(self.params) * len(self.nodes)
        while True:
            first = line(optional=True)
            if first is None:
                break
            if len(self.values) + self.width > _MAX_VALUES:
                self.fail(_TOO_BIG)
            for j, node in enumerate(self.nodes):
                row = (line() if j else first).split()
                if len(row) != 7 + len(self.params) or _id(row[0]) != _id(node):
                    self.fail('行列数或节点顺序不符，期望 / Check column count and node order. Expected · ' + node)
                try:
                    if not all(_UINT.fullmatch(v) for v in row[1:7]):
                        raise ValueError
                    stamp = int((datetime(*map(int, row[1:7])) - _EPOCH).total_seconds())
                except (ValueError, OverflowError):
                    self.fail('无效日期或时钟 / Invalid date or clock')
                if j == 0:
                    if self.times:
                        diff = stamp - self.times[-1]
                        if diff <= 0 or diff % self.step:
                            self.fail('时刻重复、逆序或偏离报告步 / Repeated, reversed or off-step time')
                        self.gaps |= diff != self.step
                    self.times.append(stamp)
                elif stamp != self.times[-1]:
                    self.fail('同一时段的节点时刻不一致 / Different node times in one period')
                for k, v in enumerate(row[7:]):
                    if not _NUMBER.fullmatch(v) or not isfinite(x := float(v)) or abs(x) > 1e35:
                        self.fail('非有效数值或超出范围 / Invalid or out-of-range value')
                    if x < 0:
                        if k:
                            self.fail('浓度不能为负 / Negative concentration')
                        self.negative = True
                    self.values.append(x)
        if len(self.times) < 2:
            self.fail('需至少两个完整时刻 / At least two complete times are required')

    def summary(self):
        return dict(name=self.path.name, title=self.title, step=self.step, start=_stamp(self.times[0]),
                    end=_stamp(self.times[-1]), periods=len(self.times), nodes=len(self.nodes),
                    sample=self.nodes[:6], params=self.params, gaps=self.gaps, negative=self.negative)

    def at(self, stamp):
        """Interpolate flow and concentrations separately at the report instant."""
        if stamp < self.times[0] or stamp > self.times[-1]:
            return None
        j = bisect_left(self.times, stamp)
        k = j * self.width
        if stamp == self.times[j]:
            return self.values[k:k+self.width]
        frac = (stamp - self.times[j-1]) / (self.times[j] - self.times[j-1])
        return [a*(1-frac) + b*frac for a, b in zip(self.values[k-self.width:k], self.values[k:k+self.width])]


class _Merge:
    def __init__(self, a, b):
        if a.path.samefile(b.path):
            raise ValueError('请选择两个不同的接口文件 / Choose two different interface files')
        self.files = (a, b)
        self.step = min(a.step, b.step)
        self.first = min(a.times[0], b.times[0])
        self.last = max(a.times[-1], b.times[-1])
        if max(a.step, b.step) % self.step or (a.times[0] - b.times[0]) % self.step:
            raise ValueError('为保留全部原始时刻，请用整倍数步长并对齐起点 / Use aligned start times and steps with an integer ratio.')
        self.n = (self.last - self.first) // self.step + 1
        self.nodes = a.nodes + [x for x in b.nodes if _id(x) not in a.rows]
        self.params = a.params.copy()
        for name, unit in b.params:
            k = a.cols.get(_id(name))
            if k is None:
                self.params.append((name, unit))
            elif unit != a.params[k][1]:
                raise ValueError(f'{name} · 单位冲突 / Units differ · {a.params[k][1]} ≠ {unit}')
        if self.n * len(self.nodes) * len(self.params) > _MAX_VALUES or len(self.nodes) > _MAX_NODES or len(self.params) > 255:
            raise ValueError(_TOO_BIG)
        if len(self.params) > 1 and (a.negative or b.negative):
            raise ValueError('有反向流时无法安全折算混合浓度 / Reverse flow makes concentration mixing ambiguous.')
        self.common = [x for x in a.nodes if _id(x) in b.rows]
        self.warnings = []
        if a.digest == b.digest:
            self.warnings.append('identical')
        if self.common:
            self.warnings.append('common')
        if a.cols.keys() != b.cols.keys():
            self.warnings.append('missing')
        if a.gaps or b.gaps or a.step != b.step:
            self.warnings.append('linear')
        if (a.times[0], a.times[-1]) != (b.times[0], b.times[-1]):
            self.warnings.append('outside')
        if a.negative or b.negative:
            self.warnings.append('signed')

    def summary(self):
        return dict(step=self.step, start=_stamp(self.first), end=_stamp(self.last), periods=self.n,
                    nodes=len(self.nodes), sample=self.nodes[:10], params=self.params, common=len(self.common),
                    shared=self.common[:10], warnings=self.warnings)

    def render(self, title):
        if not isinstance(title, str) or len(title) > 120 or (title and not title.isprintable()):
            raise ValueError('说明限单行 120 字符 / Use a single line of up to 120 characters')
        out = BytesIO()

        def put(content):
            row = content.encode('utf8')
            if len(row) > _MAX_LINE:
                raise ValueError('行过长，请减少污染物 / Too many pollutants to fit a SWMM 5.1 line')
            out.write(row + b'\r\n')
            if out.tell() > _MAX_FILE:
                raise ValueError(_TOO_BIG)

        put('SWMM5 Interface File')
        put(title.strip())
        put(str(self.step))
        put(str(len(self.params)))
        for name, unit in self.params:
            put(name + ' ' + unit)
        put(str(len(self.nodes)))
        for node in self.nodes:
            put(node)
        put('Node Year Mon Day Hr Min Sec ' + ' '.join(name for name, _ in self.params))
        a, b = self.files

        def indices(f):
            return ([(f.rows[_id(x)] * len(f.params) if _id(x) in f.rows else None) for x in self.nodes],
                    [f.cols.get(_id(name)) for name, _ in self.params[1:]])

        ar, ac = indices(a)
        br, bc = indices(b)
        for s in range(self.first, self.last + 1, self.step):
            stamp = _stamp(s).replace('-', ' ').replace(':', ' ')
            av, bv = a.at(s), b.at(s)
            for node, ai, bi in zip(self.nodes, ar, br):
                qa = av[ai] if av is not None and ai is not None else 0
                qb = bv[bi] if bv is not None and bi is not None else 0
                q = qa + qb
                if abs(q) > 1e35:
                    raise ValueError('合并流量超出范围 / Combined flow is out of range')
                values = [q]
                for i, j in zip(ac, bc):
                    ma = qa * av[ai+i] if qa and i is not None else 0
                    mb = qb * bv[bi+j] if qb and j is not None else 0
                    values.append((ma + mb) / q if q > 1e-6 else 0)
                put(node + ' ' + stamp + ' ' + ' '.join(format(x, '.15g') for x in values))
        return out.getvalue()


def combine(first, second, title=''):
    """Programmatic variant for tests, with the same validation as the desktop."""
    pair = _Merge(_Table(first), _Table(second))
    return pair.summary(), pair.render(title)


def dispatch(host, a):
    """Only native file dialogs supply paths. Web UI passes opaque slot IDs."""
    op = a.get('op')
    if op == 'open':
        ticket = secrets.token_hex(16)
        host._combine7 = (ticket, {})
        return ticket
    ticket, slots = getattr(host, '_combine7', (None, {}))
    if not ticket or ticket != a.get('ticket'):
        raise ValueError(_STALE)
    if op == 'close':
        host._combine7 = (None, {})
        return True
    if op == 'pick' and a.get('slot') in ('A', 'B'):
        label = 'Routing interface' if host._lang == 'en' else '水力接口文本'
        p = host._ask('dat txt int ifc *', label)
        if not p:
            return None
        table = _Table(p)
        ref = secrets.token_hex(12)
        slots[a['slot']] = (ref, table)
        return dict(ref=ref, **table.summary())
    if op not in ('check', 'save') or any(k not in slots or slots[k][0] != a.get(k) for k in ('A', 'B')):
        raise ValueError(_STALE)
    pair = _Merge(slots['A'][1], slots['B'][1])
    if op == 'check':
        return pair.summary()
    if pair.warnings and a.get('confirmed') is not True:
        raise ValueError('请先确认合并口径 / Review and confirm the merge settings first.')
    p = host._ask('dat', 'SWMM5', 'Combined.dat')
    if not p:
        return None
    p = Path(p)
    if p.suffix.lower() != '.dat' or p.exists() or p.is_symlink() or ':' in p.name:
        raise ValueError(_NEW)
    for table in pair.files:
        if sha256(_read(table.path)).digest() != table.digest:
            raise ValueError(_STALE)
    content = pair.render(a.get('title', ''))
    if host._combine7[0] != ticket or any(slots[k][0] != a.get(k) for k in ('A', 'B')):
        raise ValueError(_STALE)
    try:
        with p.open('xb') as target:
            target.write(content)
    except FileExistsError:
        raise ValueError(_NEW) from None
    return dict(path=str(p), name=p.name, size=len(content))
