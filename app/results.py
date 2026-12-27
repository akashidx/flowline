"""Read SWMM 5.1 binary results, using only the Python standard library.

Layout references (USEPA, solver tag v5.1.15):
https://github.com/USEPA/Stormwater-Management-Model/blob/v5.1.15/src/solver/output.c
https://github.com/USEPA/Stormwater-Management-Model/blob/v5.1.15/src/solver/enums.h
Times use the model clock, with no timezone or daylight saving shift.
"""
import datetime
import math
import mmap
import os
import struct


_MAGIC = 516114522
_KINDS = ('sub', 'node', 'link', 'sys')
_FLOW = ('CFS', 'GPM', 'MGD', 'CMS', 'LPS', 'MLD')
_CONC = ('mg/L', 'μg/L', 'count/L')
_FLOAT = struct.Struct('<f').unpack_from


def _variables(flow, pollutants):
    si = flow >= 3
    depth = 'mm' if si else 'in'
    intensity, evap = depth + '/h', depth + '/d'
    length, temp = ('m', '°C') if si else ('ft', '°F')
    volume = length + '³'
    q = ('ft³/s', 'gal/min', 'MGD', 'm³/s', 'L/s', 'MLD')[flow]
    water = [(p + ' 浓度', p, _CONC[u] if 0 <= u < len(_CONC) else '?')
             for p, u in pollutants]
    return {
        'sub': [
            ('降雨强度', 'Rainfall', intensity),
            ('积雪水当量', 'Snow water equivalent', depth),
            ('蒸发率', 'Evaporation', evap),
            ('下渗率', 'Infiltration', intensity),
            ('地表径流量', 'Runoff rate', q),
            ('地下水流量', 'Groundwater flow', q),
            ('地下水位', 'Groundwater elevation', length),
            ('土壤含水率', 'Soil moisture', '–')
        ] + water,
        'node': [
            ('水深', 'Depth', length),
            ('水头', 'Hydraulic head', length),
            ('蓄水体积', 'Stored volume', volume),
            ('侧向入流量', 'Lateral inflow', q),
            ('总入流量', 'Total inflow', q),
            ('溢流量', 'Flooding', q)
        ] + water,
        'link': [
            ('流量', 'Flow rate', q),
            ('水深', 'Depth', length),
            ('流速', 'Velocity', length + '/s'),
            ('蓄水体积', 'Water volume', volume),
            ('过水面积比 / 开度', 'Capacity / setting', '–')
        ] + water,
        'sys': [
            ('气温', 'Air temperature', temp),
            ('降雨强度', 'Rainfall', intensity),
            ('积雪水当量', 'Snow water equivalent', depth),
            ('下渗率', 'Infiltration', intensity),
            ('地表径流量', 'Runoff rate', q),
            ('旱季入流量', 'Dry weather inflow', q),
            ('地下水入流量', 'Groundwater inflow', q),
            ('降雨诱发入渗与入流', 'RDII', q),
            ('外部入流量', 'External inflow', q),
            ('总侧向入流量', 'Total lateral inflow', q),
            ('溢流量', 'Flooding', q),
            ('排口出流量', 'Outfall discharge', q),
            ('系统蓄水体积', 'Stored volume', volume),
            ('蒸发率', 'Evaporation', evap),
            ('潜在蒸散率', 'Potential ET', evap)
        ]
    }


def _guard(ok):
    if not ok:
        raise ValueError('SWMM OUT 文件格式不符或数据不完整 / Invalid or incomplete SWMM OUT')


def _read(f, fmt):
    st = struct.Struct('<' + fmt)
    b = f.read(st.size)
    _guard(len(b) == st.size)
    return st.unpack(b)


def _decode(data, encoding):
    for enc in (encoding, 'utf-8', 'gb18030', 'cp1252'):
        if enc:
            try:
                return data.decode(enc)
            except (UnicodeError, LookupError):
                continue
    return data.decode('latin1')


def _number(v):
    return v if math.isfinite(v) and v != -1e10 else None


class Out:
    """Zero-based series and slice access. Does not hold a file open between calls."""

    def __init__(self, path, encoding=None):
        self.path = os.path.abspath(path)
        with open(self.path, 'rb') as f:
            self._size = f.seek(0, 2)
            _guard(self._size > 52)
            f.seek(-24, 2)
            id_at, prop_at, at, n, err, magic = _read(f, '6i')
            _guard(magic == _MAGIC and 28 <= id_at <= prop_at < at < self._size - 24)
            if err or n < 1:
                raise ValueError(f'无有效计算时段 / No valid report periods (SWMM {err})')
            f.seek(0)
            magic, ver, flow, ns, nn, nl, np = _read(f, '7i')
            _guard(magic == _MAGIC and 0 <= flow < len(_FLOW))
            _guard(min(ns, nn, nl, np) >= 0 and (ns + nn + nl + np) * 5 <= prop_at-id_at)
            f.seek(id_at)
            ids = {'sys': ['System']}
            for kind, count in zip(('sub', 'node', 'link', 'poll'), (ns, nn, nl, np)):
                keys = []
                for _ in range(count):
                    length, = _read(f, 'i')
                    _guard(1 <= length <= min(1024, prop_at - f.tell()))
                    keys.append(_decode(f.read(length), encoding))
                ids[kind] = keys
            pu = _read(f, f'{np}i')
            _guard(f.tell() == prop_at)
            self.pollutants=ids.pop('poll')
            labels = _variables(flow, zip(self.pollutants, pu))
            props = {}
            for kind in _KINDS[:3]:
                width, = _read(f, 'i')
                _guard(0 < width <= 64)
                codes = _read(f, f'{width}i')
                fmt = ''.join('i' if c == 0 else 'f' for c in codes)
                _guard(f.tell()+4*width*len(ids[kind]) <= at)
                props[kind] = [[_number(x) for x in _read(f, fmt)] for _ in ids[kind]]
            self._offset, self._width, self._index = {}, {}, {}
            stride = 8
            variables = {}
            for kind in _KINDS:
                width, = _read(f, 'i')
                _guard(0 <= width <= np + 64)
                self._offset[kind] = at + stride
                self._width[kind] = width
                self._index[kind] = {key: i for i, key in enumerate(ids[kind])}
                stride += len(ids[kind]) * width * 4
                variables[kind] = vv = []
                for c in _read(f, f'{width}i'):
                    if 0 <= c < len(labels[kind]):
                        zh, en, unit = labels[kind][c]
                    else:
                        zh, en, unit = f'变量 {c}', f'Variable {c}', '?'
                    vv.append(dict(zh=zh, en=en, unit=unit, code=c))
            _, step = _read(f, 'di')
            _guard(f.tell() == at and step > 0 and at+n*stride == self._size-24)
            # The header date may precede reporting by a different period. Use
            # the date actually stored in the first record, rounded to seconds.
            first, = _read(f, 'd')
            _guard(math.isfinite(first) and -693592 <= first < 2958466)
            start = datetime.datetime(1899, 12, 30) + datetime.timedelta(seconds=round(first * 86400))
            self._stride, self._n = stride, n
            self.meta = dict(version=ver, flow=_FLOW[flow], n=n, step=step,
                             start=start.isoformat(), ids=ids, vars=variables, props=props)

    def _column(self, kind, var):
        _guard(kind in self._width and 0 <= int(var) < self._width[kind])
        return self._offset[kind] + 4 * int(var)

    def series(self, kind, id, var):
        """One object/variable over all saved times, missing values as None."""
        col = self._column(kind, var) + self._index[kind][id] * self._width[kind] * 4
        with open(self.path, 'rb') as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
            _guard(len(mm) == self._size)
            return [_number(_FLOAT(mm, pos)[0])
                    for pos in range(col, self._size - 24, self._stride)]

    def slice(self, index, kind, var):
        """One variable at one saved time, keyed by object ID."""
        index = int(index)
        _guard(0 <= index < self._n)
        col = self._column(kind, var) + index * self._stride
        spacing = 4 * self._width[kind]
        keys = self.meta['ids'][kind]
        if not keys:
            return {}
        with open(self.path, 'rb') as f:
            f.seek(col)
            size = (len(keys) - 1) * spacing + 4
            buf = f.read(size)
            _guard(len(buf) == size)
            return {key: _number(_FLOAT(buf, i * spacing)[0]) for i, key in enumerate(keys)}

    def node_peaks(self, code):
        """Peaks at stored instants only. A partial, missing or ambiguous series stays blank."""
        _guard(code in (0, 5))
        fields = [i for i, f in enumerate(self.meta['vars']['node']) if f['code'] == code]
        names = self.meta['ids']['node']
        if not names or len(fields) != 1 or len(set(names)) != len(names):
            return []
        col = self._column('node', fields[0])
        spacing = self._width['node'] * 4
        high = [float('-inf')] * len(names)
        # Walk the file chronologically once, without building an N × T matrix.
        with open(self.path, 'rb') as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
            _guard(len(mm) == self._size)
            for pos in range(col, self._size - 24, self._stride):
                for i in range(len(names)):
                    if high[i] is None:
                        continue
                    x = _number(_FLOAT(mm, pos + i * spacing)[0])
                    if x is None or x > high[i]:
                        high[i] = x
        return list(zip(names, high))
