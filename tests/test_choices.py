import pytest

from hoi import choices as C
from hoi import optimizer as opt
from hoi.player import DEFAULT, Player


def test_every_default_key_has_a_card_and_vice_versa():
    assert set(C.REGISTRY) == set(DEFAULT), (set(C.REGISTRY) ^ set(DEFAULT))


def test_baseline_is_legal():
    assert C.validate(dict(DEFAULT)) == []


def _same_space(a, b):
    assert [p.name for p in a.params] == [p.name for p in b.params]
    for p, q in zip(a.params, b.params):
        assert type(p) is type(q) and p.path == q.path, p.name
        if hasattr(p, "choices"):
            assert p.choices == q.choices
        else:
            assert (p.low, p.high) == (q.low, q.high), p.name
            if hasattr(p, "start"):
                assert (p.start, p.end, p.allow_none) == (q.start, q.end, q.allow_none)


def test_profiles_reproduce_existing_spaces():
    _same_space(C.search_space("compact_german"), opt.compact_german_space())
    _same_space(C.search_space("default_german"), opt.default_german_space())


def test_illegal_choices_refused():
    bad = {"air_share": 0.95, "economy": "plan", "ussr_date": "pas-une-date", "foo": 1,
           "early_justify_date": "1937-01-01", "reactive_rules": {"x": 1}}
    msgs = " | ".join(C.validate(bad))
    for frag in ("air_share", "economy", "ussr_date", "foo", "early_justify_date", "reactive_rules"):
        assert frag in msgs
    assert C.validate({"economy": None})  # non nullable


def test_game_file_context():
    ctx = C.LegalityContext(focuses={"GER_a"}, laws={"war_economy"})
    assert C.validate({"focus_priorities": ["GER_a"], "law_priorities": {"war_economy": 1}}, ctx=ctx) == []
    e = C.validate({"focus_priorities": ["GER_zzz"], "law_priorities": {"slavery": 1}}, ctx=ctx)
    assert len(e) == 2


def test_country_filter_open_door():
    ger, fra = C.for_country("GER"), C.for_country("FRA")
    assert set(fra) < set(ger) and "ussr_date" not in fra and "production" in fra
    assert C.validate({"ussr_date": "1941-06-01"}, tag="FRA")  # non disponible pour la France


def test_group_switch_is_ablation():
    s = dict(DEFAULT, air_share=0.4, armor_share=0.3, refineries=9)
    off = C.disable_groups(s, ["production"])
    assert off["air_share"] == DEFAULT["air_share"] and off["armor_share"] == DEFAULT["armor_share"]
    assert off["refineries"] == 9  # un autre groupe n'est pas touché
    with pytest.raises(ValueError):
        C.disable_groups(s, ["inconnu"])
    # l'espace sans le groupe production n'a plus de dimension de production
    sp = C.search_space("default_german", disabled_groups=["production"])
    assert not any(p.name.startswith("prod_") or p.name == "production" for p in sp.params)


def test_registry_space_decodes_into_valid_player():
    sp = C.search_space("default_german")
    import random
    for i in range(50):
        st = sp.decode(sp.sample_uniform(random.Random(i)))
        Player(None, st)  # ne lève pas
        assert C.validate(st, "GER") == []


def test_add_choice_requires_engine_default():
    with pytest.raises(ValueError):
        C.add_choice(C.Choice("spain_volunteers", "diplomatie", "bool"))
    with pytest.raises(ValueError):
        C.add_choice(C.REGISTRY["economy"])
