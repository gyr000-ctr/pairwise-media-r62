import math

import pytest

import buffpriority

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

def _b():
    return buffpriority.BuffPriority()

CASES = [
    ("empty", lambda: _b().value() == 1.0),
    ("apply", lambda: (lambda b: (b.apply('a', 'g1', 1, 0.5), b.value())[1] == 0.5)(_b())),
    ("mutex", lambda: (lambda b: (b.apply('a', 'g', 1, 0.5), b.apply('c', 'g', 2, 0.8), b.value())[2] == 0.8)(_b())),
    ("keep_high", lambda: (lambda b: (b.apply('a', 'g', 2, 0.5), b.apply('c', 'g', 1, 0.8), b.value())[2] == 0.5)(_b())),
    ("cross_group", lambda: (lambda b: (b.apply('a', 'g1', 1, 0.5), b.apply('b', 'g2', 1, 0.5), b.value())[2] == 0.25)(_b())),
    ("remove", lambda: (lambda b: (b.apply('a', 'g1', 1, 0.5), b.remove('a'), b.value())[2] == 1.0)(_b())),
    ("bad_group", lambda: _raises(lambda: _b().apply('a', '', 1, 0.5))),
    ("bad_priority", lambda: _raises(lambda: _b().apply('a', 'g', -1, 0.5))),
    ("bad_mult", lambda: _raises(lambda: _b().apply('a', 'g', 1, -1.0))),
    ("type", lambda: isinstance(_b().apply('a', 'g', 1, 0.5), float)),
    ("det", lambda: (_b().apply('a', 'g', 1, 0.5), _b().value())[1] == (_b().apply('a', 'g', 1, 0.5), _b().value())[1]),
    ("no_mut", lambda: _b().apply('a', 'g', 1, 0.5) is not None),
    ("active_type", lambda: isinstance(_b().active(), list)),
    ("commute", lambda: (lambda b: (b.apply('a', 'g1', 1, 0.5), b.apply('b', 'g2', 1, 0.8), b.value())[2])(_b()) == (lambda b: (b.apply('b', 'g2', 1, 0.8), b.apply('a', 'g1', 1, 0.5), b.value())[2])(_b())),
    ("float", lambda: isinstance(_b().value(), float)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
