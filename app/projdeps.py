"""Pure SWMM 5.1 project dependency scan. No paths are opened or resolved."""
import re

__all__ = ['scan_dependencies']

_HEADER = re.compile(r'\[\s*([^\[\];]+?)\s*\]\s*(?:;.*)?')
_FIELD = re.compile(r'"([^"]*)"|([^;\s"]+)')
_COMMON = {'RAINFALL', 'RUNOFF', 'HOTSTART', 'RDII'}
_INTERFACES = {'USE': _COMMON | {'INFLOWS'}, 'SAVE': _COMMON | {'OUTFLOWS'}}
_GAGE_TYPES = {'INTENSITY', 'VOLUME', 'CUMULATIVE'}


def _fields(line):
    """Return (unquoted value, start, end) triples. Offsets include the quotes."""
    fields = []
    pos = 0
    while pos < len(line):
        if line[pos].isspace():
            pos += 1
            continue
        if line[pos] == ';':
            break
        match = _FIELD.match(line, pos)
        if match is None:
            return []  # Unclosed quote
        end = match.end()
        if end < len(line) and not (line[end].isspace() or line[end] == ';'):
            return []  # Glued quoted and unquoted fragments
        value = match[1] if match[1] is not None else match[2]
        fields.append((value, pos, end))
        pos = end
    return fields


def _slot(section, fields):
    """Select a file field only at a declared SWMM grammar position."""
    n = len(fields)
    if not n:
        return None
    head = fields[0][0].upper()
    if section in ('FILES', 'FILE') and n >= 3:
        kind = fields[1][0].upper()
        if kind in _INTERFACES.get(head, ()):
            return 2, ('write' if head == 'SAVE' else 'read'), kind
    elif section in ('RAINGAGES', 'RAINGAGE') and n >= 6:
        if fields[1][0].upper() in _GAGE_TYPES and fields[4][0].upper() == 'FILE':
            return 5, 'read', 'RAIN'
    elif section == 'TIMESERIES' and n >= 3 and fields[1][0].upper() == 'FILE':
        return 2, 'read', 'TIMESERIES'
    elif section == 'TEMPERATURE' and n >= 2 and head == 'FILE':
        # WINDSPEED FILE and [EVAPORATION] FILE use this same climate file.
        return 1, 'read', 'CLIMATE'
    elif section == 'LID_USAGE' and n >= 9:
        # Number of units = 0 disables the LID before the report is opened.
        if re.match(r'^\+?0*[1-9]', fields[2][0]):
            return 8, 'write', 'LID_REPORT'
    elif section == 'BACKDROP' and n >= 2 and head == 'FILE':
        return 1, 'read', 'BACKDROP'
    return None


def _references(inp):
    if not isinstance(inp, str):
        raise TypeError('Expected decoded INP text')
    section = ''
    sections = {'FILES','FILE','RAINGAGES','RAINGAGE','TIMESERIES',
                'TEMPERATURE','LID_USAGE','BACKDROP'}
    for number, line in enumerate(inp.splitlines(), 1):
        key = (line.lstrip('\ufeff') if number == 1 else line).lstrip()
        if not key or key.startswith(';'):
            continue
        if key.startswith('['):
            header = _HEADER.fullmatch(key)
            section = header[1].strip().upper() if header else ''
            continue
        if section not in sections:
            continue
        fields = _fields(line)
        found = _slot(section, fields)
        if found is None:
            continue
        index, mode, kind = found
        value, start, end = fields[index]
        if kind == 'BACKDROP' and len(fields) > 2:
            # The GUI-only backdrop path occupies the entire remainder.
            end = fields[-1][2]
            value = line[start:end]
            if '"' in value:
                continue
        if not value.strip() or value == '*' or '\x00' in value:
            continue
        item = dict(section=section, line=number, token=value, mode=mode, kind=kind)
        yield item, start, end


def scan_dependencies(inp: str) -> list[dict]:
    """List declared references in source order, retaining repeated uses.

    'line' is one-based. 'token' preserves the original spelling and path
    separators without surrounding double quotes. A read or write declaration
    does not imply that a conditional run will actually open the file.
    """
    return [item for item, _, _ in _references(inp)]
