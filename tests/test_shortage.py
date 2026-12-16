"""La perte de production par pénurie, sur des cas relevés dans le jeu (version 1.20.2.1, 16/12/2026)."""
import pytest

from hoi.industry import lack_penalty


def test_two_missing_resources():
    # LIT, chaîne de 3 usines : manque 3 de tungstène et 4 d'acier, `speed` observé pour une perte de 10 %
    available, short = {"tungsten": 0, "steel": 2}, {}
    assert lack_penalty({"tungsten": 1, "steel": 2}, 3, available, short) == pytest.approx(0.10)


def test_shortage_carries_to_the_next_line():
    available, short = {"steel": 0}, {}
    assert lack_penalty({"steel": 2}, 1, available, short) == pytest.approx(0.10)
    assert lack_penalty({"steel": 2}, 1, available, short) == pytest.approx(0.20)


def test_cap_per_factory_and_factor():
    assert lack_penalty({"steel": 30}, 2, {"steel": 0}, {}) == pytest.approx(1.0)
    assert lack_penalty({"steel": 2}, 1, {"steel": 0}, {}, factor=-0.5) == pytest.approx(0.05)
