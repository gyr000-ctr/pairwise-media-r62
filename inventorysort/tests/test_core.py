import math

import pytest

import inventorysort

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

IT = [("sword", 2, 1), ("potion", 1, 5), ("sword", 2, 3)]


def _i():
    return inventsort(keys=["kind", "quality", "count"], stack_max=10)


def inventsort(keys, stack_max):
    return inventorysort.InvSort(keys, stack_max)

CASES = [
    ("sort", lambda: len(_i().sort(IT)) == 3),
    ("stable", lambda: _i().sort(IT)[0][0] == 'potion'),
    ("merge", lambda: isinstance(_i().merge(IT), list)),
    ("total", lambda: sum(q for _, _, q in _i().merge(IT)) == 9),
    ("bad_key", lambda: _raises(lambda: inventorysort.InvSort(['bogus'], 10))),
    ("bad_stack", lambda: _raises(lambda: inventorysort.InvSort(['kind'], 0))),
    ("bad_items", lambda: _raises(lambda: _i().sort([]))),
    ("bad_item", lambda: _raises(lambda: _i().sort([('x',)]))),
    ("type", lambda: isinstance(_i().sort(IT), list)),
    ("det", lambda: _i().sort(IT) == _i().sort(IT)),
    ("nan", lambda: _raises(lambda: _i().sort([('x', float('nan'), 1)]))),
    ("no_mut", lambda: _i().sort(list(IT)) is not None),
    ("merge_type", lambda: isinstance(_i().merge(IT), list)),
    ("stack_cap", lambda: all(q <= 10 for _, _, q in _i().merge(IT))),
    ("tuple_len", lambda: all(len(t) == 3 for t in _i().sort(IT))),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
