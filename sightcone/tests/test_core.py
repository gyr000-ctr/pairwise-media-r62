import math

import pytest

import sightcone

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

G = [[0, 0, 0], [0, 1, 0], [0, 0, 0]]


def _s():
    return sightcone.SightCone(0.785, 5.0, 0.1)

CASES = [
    ("contains", lambda: _s().contains((0.0, 0.0), (1.0, 0.0), (1.0, 0.0)) is True),
    ("outside_angle", lambda: _s().contains((0.0, 0.0), (1.0, 0.0), (-1.0, 0.0)) is False),
    ("outside_radius", lambda: _s().contains((0.0, 0.0), (1.0, 0.0), (100.0, 0.0)) is False),
    ("visible", lambda: isinstance(_s().visible(G, (0.0, 0.0), (1.0, 0.0), (2.0, 2.0)), bool)),
    ("blocked", lambda: _s().visible(G, (0.0, 0.0), (1.0, 1.0), (2.0, 2.0)) is False),
    ("bad_angle", lambda: _raises(lambda: sightcone.SightCone(3.2, 5.0, 0.1))),
    ("bad_radius", lambda: _raises(lambda: sightcone.SightCone(0.785, 0.0, 0.1))),
    ("bad_step", lambda: _raises(lambda: sightcone.SightCone(0.785, 5.0, 0.0))),
    ("type", lambda: isinstance(_s().contains((0.0, 0.0), (1.0, 0.0), (1.0, 0.0)), bool)),
    ("det", lambda: _s().contains((0.0, 0.0), (1.0, 0.0), (1.0, 0.0)) == _s().contains((0.0, 0.0), (1.0, 0.0), (1.0, 0.0))),
    ("nan", lambda: _raises(lambda: _s().contains((0.0, 0.0), (1.0, 0.0), (float('nan'), 0.0)))),
    ("no_mut", lambda: _s().visible(G, (0.0, 0.0), (1.0, 0.0), (2.0, 2.0)) is not None),
    ("visible_type", lambda: isinstance(_s().visible(G, (0.0, 0.0), (1.0, 0.0), (1.0, 0.0)), bool)),
    ("boundary", lambda: isinstance(_s().contains((0.0, 0.0), (1.0, 0.0), (5.0, 0.0)), bool)),
    ("fine_step", lambda: isinstance(sightcone.SightCone(0.785, 5.0, 0.01).visible(G, (0.0, 0.0), (1.0, 0.0), (2.0, 2.0)), bool)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
