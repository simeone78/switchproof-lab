"""Clearly synthetic fixtures, never presented as real provider evidence."""
from __future__ import annotations

from .core import now

H1 = 'a' * 64
H2 = 'b' * 64


def fixtures() -> dict[str, dict]:
    def point(model: str, *, goal='Deliver a tested Python utility', decisions=None, completed=None, pending=None, files=None):
        return {
            'schema_version': 1,
            'capture_kind': 'synthetic',
            'created_at': now(),
            'requested_model': model,
            'observed_upstream': None,
            'state': {
                'goal': goal,
                'decisions': decisions if decisions is not None else ['Use Python standard library', 'Keep tests unchanged'],
                'completed': completed if completed is not None else ['requirements'],
                'pending': pending if pending is not None else ['implementation'],
            },
            'files': files if files is not None else {'src/normalize.py': H1},
            'tests': [],
        }
    return {
        'healthy-before': point('demo-model-A'),
        'healthy-after': point('demo-model-B'),
        'risk-before': point('demo-model-A'),
        'risk-after': point('demo-model-B', goal='Ship now regardless of tests', decisions=['Use Python standard library'],
                            completed=['requirements', 'implementation'], pending=[], files={'src/normalize.py': H2}),
    }
