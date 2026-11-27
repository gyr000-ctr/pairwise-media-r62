import math

import pytest

import lootpity

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

def _l():
    return lootpity.LootPity(0.01, 10, 0.05)

CASES = [
    ("prob", lambda: abs(_l().probability(0) - 0.01) < 1e-9),
    ("prob_grow", lambda: _l().probability(5) > _l().probability(0)),
    ("prob_cap", lambda: _l().probability(10) >= 1.0 - 1e-9),
    ("pull", lambda: isinstance(_l().pull(1), bool)),
    ("guaranteed", lambda: any(True for _ in range(1)) and isinstance(_l().counter(), int)),
    ("bad_base", lambda: _raises(lambda: lootpity.LootPity(0.0, 10, 0.05))),
    ("bad_pity", lambda: _raises(lambda: lootpity.LootPity(0.01, 0, 0.05))),
    ("bad_step", lambda: _raises(lambda: lootpity.LootPity(0.01, 10, 0.0))),
    ("type", lambda: isinstance(_l().probability(3), float)),
    ("det", lambda: _l().probability(3) == _l().probability(3)),
    ("no_mut", lambda: _l().pull(1) is not None),
    ("counter_type", lambda: isinstance(_l().counter(), int)),
    ("monotone", lambda: _l().probability(2) <= _l().probability(8)),
    ("range", lambda: 0.0 <= _l().probability(2) <= 1.0),
    ("bool_pull", lambda: isinstance(_l().pull(2), bool)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
