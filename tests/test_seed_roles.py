"""Lot A2 : une graine ne sert qu'à un rôle ; le rôle « test » est journalisé. Aucun moteur, aucun jeu."""
import pytest

from hoi.seed_roles import ROLES, SeedBook, SeedReuse


def test_draws_are_disjoint_across_roles_and_calls():
    b = SeedBook()
    got = {r: [] for r in ROLES}
    for _ in range(20):
        for r in ROLES:
            got[r] += b.draw(r, 7, purpose="essai")
    allseeds = [s for r in ROLES for s in got[r]]
    assert len(allseeds) == len(set(allseeds)) == 20 * 7 * 3
    b.check_disjoint()
    for r in ROLES:
        assert b.used(r) == set(got[r])
        assert all(b.role_of(s) == r for s in got[r])


def test_draws_are_deterministic_for_the_same_master_and_calls():
    a, b = SeedBook(master=7), SeedBook(master=7)
    assert a.draw("search", 5) == b.draw("search", 5)
    assert a.draw("select", 4) == b.draw("select", 4)
    assert SeedBook(master=8).draw("search", 5) != SeedBook(master=7).draw("search", 5)


def test_seeds_are_valid_integers():
    for s in SeedBook().draw("search", 200):
        assert isinstance(s, int) and 1 <= s < 2**31


def test_test_role_requires_a_purpose_and_is_journaled():
    b = SeedBook()
    with pytest.raises(ValueError):
        b.draw("test", 3)
    with pytest.raises(ValueError):
        b.draw("test", 3, purpose="   ")
    seeds = b.draw("test", 3, purpose="valeur finale de la politique X")
    j = b.test_journal()
    assert len(j) == 1 and j[0]["seeds"] == seeds and "politique X" in j[0]["purpose"]
    b.draw("search", 2)
    assert len(b.test_journal()) == 1                  # les autres rôles n'entrent pas dans le journal « test »


def test_reserve_legacy_seeds_prevents_redistribution_and_conflicts():
    legacy = [104729, 224737, 350377, 479909]
    b = SeedBook()
    b.reserve("test", legacy, "graines hors recherche des anciennes campagnes")
    drawn = set(b.draw("search", 500)) | set(b.draw("select", 500))
    assert not (drawn & set(legacy))
    with pytest.raises(SeedReuse):
        b.reserve("search", [legacy[0]])
    b.reserve("test", [legacy[0]])                      # même rôle : sans effet


def test_require_guard_catches_reuse():
    b = SeedBook()
    s_search = b.draw("search", 3)
    s_test = b.draw("test", 2, purpose="final")
    b.require("search", s_search, "génération")
    b.require("test", s_test, "estimation finale")
    with pytest.raises(SeedReuse):
        b.require("test", s_search, "estimation finale")        # graine de recherche utilisée pour rapporter une valeur
    with pytest.raises(SeedReuse):
        b.require("select", [123456789], "choix")               # graine inconnue du carnet


def test_persistence_continues_without_repeating(tmp_path):
    p = str(tmp_path / "seeds" / "book.json")
    b1 = SeedBook(p, master=11)
    first = b1.draw("search", 6)
    t1 = b1.draw("test", 2, purpose="rapport A")
    b2 = SeedBook(p, master=11)                         # redémarrage
    assert b2.used("search") == set(first) and b2.used("test") == set(t1)
    more = b2.draw("search", 6)
    assert not (set(more) & set(first))
    assert len(b2.test_journal()) == 1
    ref = SeedBook(master=11)
    assert ref.draw("search", 6) == first and ref.draw("test", 2, purpose="x") == t1
    with pytest.raises(ValueError):
        SeedBook(p, master=12)                          # autre graine maître : refus


def test_unknown_role_and_bad_count():
    b = SeedBook()
    with pytest.raises(ValueError):
        b.draw("validation", 3)
    with pytest.raises(ValueError):
        b.draw("search", 0)
