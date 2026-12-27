"""Resolve private candidates without touching the last verified public-facing copy."""
import os
from pathlib import Path
w=Path(__file__).resolve().parent
value=os.environ.get('FLOWLINE_CANDIDATE64')
if value:
    c=Path(value).resolve(strict=True)
    if c.parent!=(w/'release64').resolve(strict=True) or not c.name.startswith('candidate-') or not (c/'private64').is_file():
        raise ValueError('Use an isolated candidate folder prepared by release64/run.py')
    out=c/'files'
    for p in [out,c/'published.json',c/'print-audit.json']:
        if p.resolve().parent!=c or p.is_symlink():raise ValueError('Candidate path changed')
    manifest=c/'published.json'
    print_record=c/'print-audit.json'
else:
    c=None
    out=w.parent/'outputs'
    manifest=w/'published.json'
    print_record=w/'print-audit.json'
