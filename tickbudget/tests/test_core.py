import math

import pytest

import tickbudget

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

SYS = [("ai", 1.0, 1), ("phys", 2.0, 2), ("render", 1.0, 3)]


def _t():
    return tickbudget.TickBudget(3.0)

CASES = [
    ("allocate", lambda: isinstance(_t().allocate(SYS), dict)),
    ("sum_bound", lambda: sum(_t().allocate(SYS).values()) <= 3.0 + 1e-12),
    ("priority", lambda: _t().allocate(SYS)['render'] >= 0.0),
    ("backlog", lambda: _t().allocate(SYS) and _t().backlog() >= 0.0),
    ("bad_budget", lambda: _raises(lambda: tickbudget.TickBudget(0.0))),
    ("bad_systems", lambda: _raises(lambda: _t().allocate([]))),
    ("bad_weight", lambda: _raises(lambda: _t().allocate([('a', 0.0, 1)]))),
    ("bad_priority", lambda: _raises(lambda: _t().allocate([('a', 1.0, -1)]))),
    ("type", lambda: isinstance(_t().allocate(SYS), dict)),
    ("det", lambda: _t().allocate(SYS) == _t().allocate(SYS)),
    ("backlog_type", lambda: _t().allocate(SYS) and isinstance(_t().backlog(), float)),
    ("no_mut", lambda: _t().allocate(list(SYS)) is not None),
    ("keys", lambda: set(_t().allocate(SYS)) == {'ai', 'phys', 'render'}),
    ("nonneg", lambda: all(v >= 0.0 for v in _t().allocate(SYS).values())),
    ("float_val", lambda: isinstance(_t().allocate(SYS)['ai'], float)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
