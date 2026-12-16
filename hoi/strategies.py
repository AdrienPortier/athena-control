"""Lot 2 : tout ce que l'Allemagne peut tenter, lu dans les fichiers du jeu.

Le catalogue (`NODES`) est écrit à la main, mais chaque référence est vérifiée contre les fichiers : un focus,
une décision, un événement ou une stratégie d'IA qui n'existe pas fait échouer `Atlas.validate`. Ce que le
catalogue dit des effets (guerres créées, événements, factions) est LU dans les récompenses des focus
(`Atlas.reads`), pas recopié.

Verdict d'un nœud (jamais de rejet sur une condition non évaluée) :
- IMPOSSIBLE   : une condition LUE et ÉVALUÉE le ferme pour toute la partie : branche cachée par le DLC ou une
                 règle de partie (`has_dlc`, `has_game_rule`), prérequis introuvable, exclusivité lue dans
                 `mutually_exclusive`, ou focus absent des fichiers ;
- POSSIBLE     : prérequis atteignables et `available` évaluée VRAIE à une des dates testées, sur le monde
                 de départ (`hoi.setup.new_world`) où l'on suppose faits les prérequis ;
- NON ÉVALUÉ   : le reste (une condition fausse au départ mais qui peut changer : effectifs, contrôle d'un
                 État, guerre en cours, gouvernement, choix d'une IA, événement), avec les conditions en cause.

Aucune partie n'est simulée ici : seulement des `check` sur l'état de départ à des dates données.
Run : python -m hoi.strategies   (écrit STRATEGIES.md)
"""
import contextlib
import datetime as dt
import itertools
import os
import re
from dataclasses import dataclass, field

from clausewitz import get, items

from . import setup as _setup       # noqa: F401  fixe l'ordre d'import (cycle forces / modifiers / script)
from . import justify
from .script import Ctx, check

POSSIBLE, IMPOSSIBLE, UNEVALUATED = "possible", "impossible", "non évalué"
RANK = {POSSIBLE: 0, UNEVALUATED: 1, IMPOSSIBLE: 2}
DATES = tuple(dt.date.fromisoformat(d) for d in (
    "1936-01-01", "1937-01-01", "1938-01-01", "1938-09-01", "1939-01-01", "1939-09-01", "1940-06-01",
    "1941-06-01", "1943-01-01"))
PERMANENT = ("has_dlc", "has_game_rule")        # conditions qu'aucune action du joueur ne change
EFFECT_KEYS = ("create_wargoal", "declare_war_on", "add_to_faction", "annex_country", "give_guarantee",
               "start_civil_war", "create_faction_from_template", "transfer_state", "puppet")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _text(block):
    if not isinstance(block, list):
        return str(block)
    out = []
    for k, op, v in block:
        if k in ("custom_effect_tooltip", "tooltip", "log", "hidden_trigger"):
            continue
        out.append(_text(v) if k is None else f"{k} {op or '='} " + ("{ " + _text(v) + " }" if isinstance(v, list) else str(v)))
    return " ".join(out)


def atom_groups(block):
    """Entrées de premier niveau d'un bloc de conditions ; une chaîne if / else_if / else reste d'un seul tenant."""
    groups = []
    for entry in block:
        k = entry[0]
        if groups and k is not None and k.lower() in ("else", "else_if") and groups[-1][0][0] is not None                 and groups[-1][0][0].lower() in ("if", "else_if"):
            groups[-1].append(entry)
        else:
            groups.append([entry])
    return groups


def safe_check(ctx, block):
    """`check` qui rend None (non évalué) si le lecteur de conditions du simulateur plante sur ce bloc."""
    try:
        return check(ctx, block)
    except (ValueError, TypeError, KeyError, AttributeError, IndexError):
        SAFE_ERRORS.append(_text(block)[:80])
        return None


SAFE_ERRORS = []


def scan(block, keys, depth=9):
    """(clé, valeur) de chaque entrée dont la clé est dans `keys`, à toute profondeur."""
    out = []
    if depth < 0 or not isinstance(block, list):
        return out
    for k, _, v in block:
        if k in keys:
            out.append((k, v))
        if isinstance(v, list):
            out += scan(v, keys, depth - 1)
    return out


def positive_wars(block, negated=False):
    """Pays dont `has_war_with = X` est exigé (hors NOT / NOR) dans un bloc de conditions."""
    out = []
    for k, _, v in block:
        if k is None:
            continue
        if k == "has_war_with" and not negated and not isinstance(v, list):
            out.append(v)
        elif isinstance(v, list):
            out += positive_wars(v, negated or k in ("NOT", "nor", "NOR"))
    return out


# ------------------------------------------------------------------------------------------ catalogue

@dataclass(frozen=True)
class Means:
    """Un moyen d'entrer en guerre (ou d'obtenir un pays) : focus, justification, événement, appel, garantie."""
    kind: str                      # focus | justification | evenement | appel | garantie
    via: str
    focuses: tuple = ()            # focus allemands qui le donnent (le moyen suit leur verdict)
    events: tuple = ()
    decisions: tuple = ()
    strategy: str = ""             # stratégie d'IA lue (garantie)
    assume: tuple = ()             # focus supposés faits pour évaluer la stratégie
    wargoal: str = "take_state"    # type de but pour une justification


@dataclass(frozen=True)
class Node:
    id: str
    label: str
    kind: str                      # economie | armee | politique | diplomatie | guerre | allie
    focuses: tuple = ()            # tous requis (ET) ; noms sans le préfixe GER_
    decisions: tuple = ()
    events: tuple = ()
    target: str = ""               # guerre / allié : pays visé
    means: tuple = ()
    partner: tuple = ()            # focus du partenaire (allié), évalués avec le partenaire comme racine
    needs: tuple = ()              # (autre nœud, raison lue) : à avoir fait avant
    note: str = ""

    @property
    def ger(self):
        return tuple("GER_" + f for f in self.focuses)


def _n(id, label, kind, focuses="", decisions="", events="", target="", means=(), partner="", needs=(), note=""):
    split = lambda s: tuple(x for x in s.split() if x)
    return Node(id, label, kind, split(focuses), split(decisions), split(events), target, tuple(means),
                split(partner), tuple(needs), note)


def _m(kind, via, focuses="", events="", decisions="", strategy="", assume="", wargoal="take_state"):
    split = lambda s: tuple(x for x in s.split() if x)
    return Means(kind, via, tuple("GER_" + f for f in split(focuses)), split(events), split(decisions), strategy,
                 tuple("GER_" + f for f in split(assume)), wargoal)


GROWTH = "prioritize_economic_growth currency_reforms lower_taxes abolish_price_controls"


def _nodes():
    n = []
    # ---- économie
    n += [
        _n("eco_croissance", "Croissance économique (fin des bons MEFO)", "economie", GROWTH,
           "GER_cancel_mefos GER_mefo_bills_mission", note="exclusif du plan de quatre ans"),
        _n("eco_plan_quatre_ans", "Plan de quatre ans, autarcie", "economie", "the_four_year_plan autarky_efforts",
           "GER_mefo_bills_mission GER_guns_before_butter"),
        _n("eco_reichswerke", "Reichswerke, industries étrangères", "economie",
           "the_four_year_plan autarky_efforts establish_the_reichswerke seize_foreign_industries"),
        _n("eco_synthetique", "Carburant synthétique (houille, Buna, Hoesch)", "economie",
           "the_four_year_plan autarky_efforts coal_liquefaction subsidize_hoesch_benzin establish_buna_werke",
           "GER_ersatz_material"),
        _n("eco_autarcie", "Autarcie atteinte", "economie",
           "the_four_year_plan autarky_efforts seize_foreign_industries coal_liquefaction subsidize_hoesch_benzin "
           "establish_buna_werke autarky_achieved"),
        _n("eco_rearmement", "Réarmement accéléré jusqu'à la planification centrale", "economie",
           "the_four_year_plan accelerate_the_rearmament_program concentrated_armament_program "
           "establish_production_targets zentrale_planung"),
        _n("eco_guerre_totale", "Guerre totale", "economie",
           "the_four_year_plan accelerate_the_rearmament_program concentrated_armament_program "
           "establish_production_targets zentrale_planung create_rustungsstab armament_rationalization totaler_krieg"),
        _n("eco_industrie_croissance", "Miracle économique puis production de guerre (branche croissance)", "economie",
           GROWTH + " housing_developments industrial_expansion invest_in_vereinigte_stahlwerke workers_rights "
           "agricultural_reforms wirtschaftswunder mass_production build_defense_industry war_production",
           note="mass_production, build_defense_industry et war_production exigent menace ou guerre"),
        _n("eco_autobahn", "Autobahn, KdF, Rur", "economie", GROWTH + " construct_the_reichsautobahn kdf_wagen_factories"),
        _n("eco_todt", "Organisation Todt autonome", "economie",
           "remilitarize_the_rhineland fuhrerprinzip ascension_of_todt form_organization_todt autonomous_organization_todt"),
        _n("eco_speer", "Plénipotentiaire à l'armement (Speer)", "economie",
           "remilitarize_the_rhineland fuhrerprinzip ascension_of_speer employ_philipp_holzmann "
           "plenipotentiary_of_armaments"),
        _n("eco_goering", "Plénipotentiaire du plan de quatre ans (Göring)", "economie",
           "remilitarize_the_rhineland fuhrerprinzip ascension_of_goring prioritize_the_four_year_plan "
           "plenipotentiary_of_the_four_year_plan"),
        _n("eco_successeur", "Succession du Führer : un successeur fort", "politique",
           "remilitarize_the_rhineland fuhrerprinzip ascension_of_todt form_organization_todt autonomous_organization_todt "
           "wunderwaffe ascension_of_goebbels ministry_of_public_enlightenment fund_the_film_department "
           "propaganda_master ascension_of_himmler expand_ss_security_duties strengthen_the_waffen_ss "
           "hegemony_of_the_ss a_strong_successor",
           note="les trois plénipotentiaires s'excluent ; le nœud choisit Todt"),
    ]
    # ---- armée, air, marine
    n += [
        _n("arm_tradition_prussienne", "Doctrine : héritage prussien", "armee",
           "develop_modern_maneuver_warfare the_prussian_legacy"),
        _n("arm_panzer", "Doctrine : nouvelle doctrine blindée", "armee",
           "develop_modern_maneuver_warfare adopt_new_panzer_doctrine panzer_troops_school advanced_panzer_research"),
        _n("arm_logistique", "Armée : système logistique", "armee",
           "develop_modern_maneuver_warfare the_prussian_legacy instill_auftragstaktik panzergrenadier "
           "improve_the_logistics_system"),
        _n("arm_vaterland", "Armée : défense de la patrie (Westwall)", "armee",
           "develop_modern_maneuver_warfare the_prussian_legacy instill_auftragstaktik panzergrenadier "
           "defend_the_vaterland", "GER_construct_the_westwall"),
        _n("arm_reorganisation", "Wehrmacht réorganisée (chef d'état-major)", "armee",
           "remilitarize_the_rhineland reorganize_the_wehrmacht"),
        _n("arm_neurath", "Prudence de von Neurath puis préparatifs de guerre", "armee",
           "remilitarize_the_rhineland heed_von_neuraths_concerns war_preparations"),
        _n("arm_officiers_indoctrines", "Corps d'officiers : indoctrinement", "armee",
           "remilitarize_the_rhineland bribe_senior_officers army_indoctrination"),
        _n("arm_officiers_autonomes", "Corps d'officiers : autonomie des écoles de guerre", "armee",
           "remilitarize_the_rhineland bribe_senior_officers autonomy_in_the_kriegsschulen"),
        _n("air_stukas", "Luftwaffe : bombardiers en piqué", "armee",
           "expanding_the_luftwaffe aeronautical_research_institute dive_bombers"),
        _n("air_tactique", "Luftwaffe : bombardiers tactiques", "armee",
           "expanding_the_luftwaffe aeronautical_research_institute tactical_bombers"),
        _n("air_ural", "Luftwaffe : programme Uralbomber", "armee",
           "expanding_the_luftwaffe aeronautical_research_institute uralbomber_program"),
        _n("air_chasse", "Luftwaffe : chasse et défense du Reich", "armee",
           "expanding_the_luftwaffe form_the_jagdwaffe reorganize_the_luftwaffe develop_the_knickebein defense_of_the_reich"),
        _n("air_parachutistes", "Parachutistes", "armee", "expanding_the_luftwaffe fallschirmjager"),
        _n("mer_plan_z", "Marine : plan Z, flotte de haute mer", "armee",
           "strengthen_the_kriegsmarine plan_z expand_kriegsmarinewerft high_seas_fleet", "GER_plan_z"),
        _n("mer_corsaires", "Marine : cuirassés corsaires", "armee",
           "strengthen_the_kriegsmarine trade_interdiction cruiser_warfare panzerschiff_raiders"),
        _n("mer_sous_marins", "Marine : guerre sous-marine", "armee",
           "strengthen_the_kriegsmarine trade_interdiction wolfpack_tactics u_boat_efforts"),
        _n("mer_domination_atlantique", "Marine : bases et domination de l'Atlantique", "armee",
           "strengthen_the_kriegsmarine re_establish_the_seekriegsleitung atlantic_naval_bases marinestosstrupp "
           "atlantic_naval_dominance"),
        _n("mer_seeherrschaft", "Marine : maîtrise des mers (flotte et guerre au commerce)", "armee",
           "strengthen_the_kriegsmarine expand_kriegsmarinewerft plan_z high_seas_fleet trade_interdiction "
           "wolfpack_tactics u_boat_efforts unrestricted_convoy_raiding seeherrschaft"),
        _n("esp_legion_condor", "Légion Condor (guerre d'Espagne)", "armee", "remilitarize_the_rhineland legion_condor"),
    ]
    # ---- branches politiques
    n += [
        _n("pol_historique", "Voie historique : remilitariser la Rhénanie", "politique", "remilitarize_the_rhineland",
           events="germany.60", note="événement germany.60 envoyé à la France ; la décision de l'IA française est lue, pas jouée"),
        _n("pol_ancienne_opposition", "Ancienne branche d'opposition à Hitler (oppose_hitler)", "politique",
           "oppose_hitler secure_the_new_state", note="remplacée par la branche Götterdämmerung"),
        _n("pol_monarchie_kaiserreich", "Kaiserreich restauré (branche monarchiste)", "politique",
           "oppose_hitler_ww tend_to_the_future_of_germany monarchist_sentiment revive_the_kaiserreich_ww "
           "return_of_the_kaiser_ww", events="wuw_GER_civil_war.7",
           note="exige un gouvernement neutre : guerre civile ou popularité, non simulée"),
        _n("pol_dictature_militaire", "Dictature militaire (branche monarchiste)", "politique",
           "oppose_hitler_ww tend_to_the_future_of_germany monarchist_sentiment revive_the_kaiserreich_ww "
           "military_dictatorship"),
        _n("pol_democratie", "Compromis monarchique et élections libres (branche démocratique)", "politique",
           "oppose_hitler_ww tend_to_the_future_of_germany monarchist_sentiment the_monarchy_compromise_ww "
           "re_establish_free_elections_ww"),
        _n("pol_communiste", "Révolution prolétarienne (branche communiste)", "politique",
           "oppose_hitler_ww tend_to_the_future_of_germany start_the_proletarian_revolution the_peoples_victory"),
        _n("pol_communiste_dictature", "Dictature du prolétariat (exclusive de la Ligue spartakiste)", "politique",
           "oppose_hitler_ww tend_to_the_future_of_germany start_the_proletarian_revolution the_peoples_victory "
           "proletarian_dictatorship"),
    ]
    # ---- diplomatie : annexions et pactes (sans guerre obligatoire)
    n += [
        _n("dip_anschluss", "Anschluss de l'Autriche", "diplomatie",
           "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss", "GER_sway_the_austrians_decision",
           events="germany.28 AUS_political_events.77",
           note="annexion sans guerre si l'Autriche cède (germany.28.a) ; but de guerre `take_state_focus` sinon"),
        _n("dip_anschluss_neurath", "Anschluss par la voie Neurath", "diplomatie",
           "remilitarize_the_rhineland heed_von_neuraths_concerns anschluss"),
        _n("dip_liechtenstein", "Coup d'État au Liechtenstein", "diplomatie",
           "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss support_a_coup_in_liechtenstein"),
        _n("dip_sudetes", "Exiger les Sudètes", "diplomatie",
           "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss demand_sudetenland",
           events="germany.40 germany.122", needs=(("dip_anschluss", "prérequis GER_anschluss"),),
           note="will_lead_to_war_with = FRA (lu)"),
        _n("dip_tcheco_amitie", "Voie de l'amitié avec la Tchécoslovaquie", "diplomatie",
           "remilitarize_the_rhineland heed_von_neuraths_concerns war_preparations befriend_czechoslovakia "
           "integrate_czechoslovakia", events="wuw_GER_diplomacy.10 wuw_GER_diplomacy.117"),
        _n("dip_vienne", "Premier arbitrage de Vienne (Hongrie)", "diplomatie",
           "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss demand_sudetenland first_vienna_award",
           events="germany.51"),
        _n("dip_fin_tchecoslovaquie", "Sort de la Tchécoslovaquie", "diplomatie",
           "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss demand_sudetenland first_vienna_award "
           "fate_of_czechoslovakia", "GER_dismantle_czechoslovakian_forts", events="germany.53 germany.55",
           note="la stratégie d'IA ENG_protect_poland_against_germany s'active après ce focus (lu)"),
        _n("dip_memel", "Revendications à l'est : Memel, Dantzig", "diplomatie",
           "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss reassert_eastern_claims", events="baltic.4"),
        _n("dip_baltes_revendications", "Revendications sur les États baltes", "diplomatie",
           "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss reassert_eastern_claims "
           "expand_claims_in_baltic"),
        _n("dip_baltes_influence", "Influence sur les États baltes", "diplomatie",
           "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss reassert_eastern_claims "
           "influence_the_baltics", "GER_influence_baltics_decision GER_invite_to_faction_decision"),
        _n("dip_dantzig_diplomatie", "Dantzig contre la Slovaquie (sans guerre)", "diplomatie",
           "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss demand_sudetenland first_vienna_award "
           "fate_of_czechoslovakia danzig_for_slovakia", events="germany.80 germany.81 germany.82",
           note="option .a : Pologne cède Dantzig ; option .b : la Pologne refuse, but de guerre `take_state_focus`"),
        _n("dip_pacte_molotov", "Pacte Molotov-Ribbentrop", "diplomatie",
           "remilitarize_the_rhineland reorganize_the_wehrmacht molotov_ribbentrop_pact", events="germany.11 germany.13",
           note="exclusif du pacte anti-soviétique"),
        _n("dip_traite_urss", "Traité avec l'URSS (échanges et technologie)", "diplomatie",
           "remilitarize_the_rhineland reorganize_the_wehrmacht molotov_ribbentrop_pact treaty_with_the_ussr",
           events="germany.75 germany.76"),
        _n("dip_alliance_urss", "Alliance avec l'URSS", "diplomatie",
           "remilitarize_the_rhineland reorganize_the_wehrmacht molotov_ribbentrop_pact treaty_with_the_ussr "
           "alliance_with_the_ussr", events="germany.89",
           note="exclusif de war_with_the_ussr (lu) : l'URSS ne peut plus être visée par ce focus"),
        _n("dip_anti_komintern", "Pacte anti-Komintern", "diplomatie", "remilitarize_the_rhineland anti_comintern_pact",
           events="germany.5"),
        _n("dip_pacte_anti_sovietique", "Pacte anti-soviétique, soutien à la Finlande", "diplomatie",
           "remilitarize_the_rhineland anti_comintern_pact anti_soviet_pact support_finland",
           note="exclusif du pacte Molotov-Ribbentrop"),
        _n("dip_axe_rome_berlin", "Axe Rome-Berlin", "diplomatie",
           "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss demand_sudetenland first_vienna_award "
           "fate_of_czechoslovakia form_rome_berlin_axis", events="generic.5",
           note="exclusif de invade_italy ; la branche Tchécoslovaquie par l'amitié donne la même clé"),
        _n("dip_roumanie", "Soumettre l'économie roumaine", "diplomatie",
           "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss demand_sudetenland first_vienna_award "
           "fate_of_czechoslovakia subjugate_romanian_economy",
           events="wuw_GER_diplomacy.111 BA_romania_german_four_year_plan.41 BA_romania_german_four_year_plan.102"),
        _n("dip_japon", "Amitié avec le Japon (pacte de non-agression)", "diplomatie",
           "remilitarize_the_rhineland anti_comintern_pact befriend_japan", events="wuw_GER_diplomacy.90"),
        _n("dip_chine", "Amitié avec la Chine", "diplomatie", "remilitarize_the_rhineland anti_comintern_pact befriend_china",
           note="exclusif de befriend_japan"),
        _n("dip_afrique", "Colonies africaines, Mittelafrika", "diplomatie",
           "remilitarize_the_rhineland anti_comintern_pact befriend_japan reclaim_former_african_colonies mittelafrika"),
        _n("dip_benelux_influence", "Influence sur le Benelux (sans guerre)", "diplomatie",
           "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss demand_sudetenland first_vienna_award "
           "fate_of_czechoslovakia influence_the_benelux",
           "GER_influence_benelux_decision GER_invite_to_faction_decision"),
        _n("dip_nordiques_influence", "Société nordique (influence, sans guerre)", "diplomatie",
           "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss reassert_eastern_claims influence_the_baltics "
           "utilize_the_nordliche_gesellschaft", "GER_influence_nordics_decision GER_invite_to_faction_decision"),
        _n("dip_suisse_or", "Or suisse (sans guerre)", "diplomatie",
           "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss demand_sudetenland first_vienna_award "
           "fate_of_czechoslovakia around_maginot war_with_france the_swiss_gold",
           note="exclusif de operation_tannenbaum"),
        _n("dip_espagne_alliance", "Alliance avec l'Espagne", "diplomatie",
           "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss demand_sudetenland first_vienna_award "
           "fate_of_czechoslovakia form_rome_berlin_axis alliance_with_spain"),
        _n("dip_portugal_alliance", "Alliance avec le Portugal", "diplomatie",
           "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss demand_sudetenland first_vienna_award "
           "fate_of_czechoslovakia form_rome_berlin_axis alliance_with_spain alliance_with_portugal"),
        _n("dip_turquie_amitie", "Amitié avec la Turquie (après guerre à l'est)", "diplomatie",
           "remilitarize_the_rhineland anti_comintern_pact war_with_the_ussr befriend_turkey influence_the_middle_east"),
    ]
    # ---- Mitteleuropa (branche monarchiste) : arbre alternatif du Reich impérial
    n += [
        _n("mit_mitteleuropa", "Mitteleuropa : Realpolitik", "politique",
           "oppose_hitler_ww tend_to_the_future_of_germany monarchist_sentiment revive_the_kaiserreich_ww "
           "return_of_the_kaiser_ww realpolitik mitteleuropa"),
        _n("mit_autriche_guerre", "Mitteleuropa : la question autrichienne", "politique",
           "oppose_hitler_ww tend_to_the_future_of_germany monarchist_sentiment revive_the_kaiserreich_ww "
           "return_of_the_kaiser_ww realpolitik mitteleuropa the_austrian_question",
           "GER_sway_the_austrians_decision", note="will_lead_to_war_with = AUS"),
        _n("mit_tchecoslovaquie_partage", "Mitteleuropa : partager la Tchécoslovaquie", "politique",
           "oppose_hitler_ww tend_to_the_future_of_germany monarchist_sentiment revive_the_kaiserreich_ww "
           "return_of_the_kaiser_ww realpolitik mitteleuropa the_austrian_question carve_up_czechoslovakia"),
        _n("mit_tchecoslovaquie_alignee", "Mitteleuropa : aligner la Tchécoslovaquie", "politique",
           "oppose_hitler_ww tend_to_the_future_of_germany monarchist_sentiment revive_the_kaiserreich_ww "
           "return_of_the_kaiser_ww realpolitik mitteleuropa the_austrian_question align_czechoslovakia",
           "GER_mitteleuropa_customs_union_decision"),
        _n("mit_est", "Mitteleuropa : front de l'est, Brest-Litovsk", "politique",
           "oppose_hitler_ww tend_to_the_future_of_germany monarchist_sentiment revive_the_kaiserreich_ww "
           "return_of_the_kaiser_ww realpolitik restore_the_brest_litovsk_borders restore_eastern_imperial_possessions"),
        _n("mit_ouest", "Mitteleuropa : rejeter Locarno, reprendre l'Alsace", "politique",
           "oppose_hitler_ww tend_to_the_future_of_germany monarchist_sentiment revive_the_kaiserreich_ww "
           "return_of_the_kaiser_ww realpolitik demand_the_return_of_southern_jutland reject_the_locarno_treaty"),
        _n("mit_italie_conquete", "Mitteleuropa : conquérir l'Italie", "politique",
           "oppose_hitler_ww tend_to_the_future_of_germany monarchist_sentiment revive_the_kaiserreich_ww "
           "return_of_the_kaiser_ww realpolitik mitteleuropa the_austrian_question carve_up_czechoslovakia "
           "the_first_berlin_award the_second_berlin_award conquer_italy"),
        _n("mit_weltpolitik", "Mitteleuropa : Weltpolitik, course navale avec la Grande-Bretagne", "politique",
           "oppose_hitler_ww tend_to_the_future_of_germany monarchist_sentiment weltpolitik the_second_naval_race"),
        _n("mit_weltpolitik_entente", "Weltpolitik : pacte de défense anglo-germanique", "politique",
           "oppose_hitler_ww tend_to_the_future_of_germany monarchist_sentiment weltpolitik "
           "accept_british_naval_dominance_ww carve_up_congo anglo_germanic_defense_pact"),
    ]
    # ---- branche communiste : guerres de la révolution
    n += [
        _n("com_autriche", "Libérer l'Autriche (branche communiste)", "politique",
           "oppose_hitler_ww tend_to_the_future_of_germany start_the_proletarian_revolution the_peoples_victory "
           "legacy_of_the_spartacus_league social_ownership liberate_austria"),
        _n("com_italie", "Libérer l'Italie (branche communiste)", "politique",
           "oppose_hitler_ww tend_to_the_future_of_germany start_the_proletarian_revolution the_peoples_victory "
           "legacy_of_the_spartacus_league social_ownership liberate_austria liberate_italy"),
        _n("com_traite_urss", "Traité de Berlin avec l'URSS, défense commune", "politique",
           "oppose_hitler_ww tend_to_the_future_of_germany start_the_proletarian_revolution the_peoples_victory "
           "sign_the_second_treaty_of_berlin defense_treaty_with_the_soviet"),
        _n("com_europe_rouge", "Europe rouge, fin de l'impérialisme", "politique",
           "oppose_hitler_ww tend_to_the_future_of_germany start_the_proletarian_revolution the_peoples_victory "
           "legacy_of_the_spartacus_league social_ownership liberate_austria spark_the_flame_of_revolution "
           "support_the_proletarian_uprising strengthen_the_proletarian_international liberate_italy "
           "the_end_to_fascist_europe red_europe root_out_imperialism"),
    ]
    return n


def _wars():
    w = []
    w += [
        _n("g_autriche", "Annexion de l'Autriche", "guerre", target="AUS", means=(
            _m("focus", "focus GER_anschluss : annexion si l'Autriche cède, sinon but take_state_focus (lu)",
               "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss", events="germany.28 AUS_political_events.77"),
            _m("justification", "décision de justification d'un but take_state contre l'Autriche"),
            _m("focus", "branche monarchiste : GER_the_austrian_question (will_lead_to_war_with = AUS)",
               "oppose_hitler_ww tend_to_the_future_of_germany monarchist_sentiment revive_the_kaiserreich_ww return_of_the_kaiser_ww realpolitik mitteleuropa the_austrian_question")),
              note="aucune guerre n'est obligatoire : le focus peut s'achever par bypass"),
        _n("g_tchecoslovaquie", "Guerre contre la Tchécoslovaquie", "guerre", target="CZE", means=(
            _m("focus", "focus GER_integrate_czechoslovakia : but annex_everything si la Tchécoslovaquie refuse",
               "remilitarize_the_rhineland heed_von_neuraths_concerns war_preparations befriend_czechoslovakia "
               "integrate_czechoslovakia", events="wuw_GER_diplomacy.117"),
            _m("focus", "focus GER_demand_sudetenland puis GER_fate_of_czechoslovakia : refus de germany.53 / germany.122",
               "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss demand_sudetenland first_vienna_award "
               "fate_of_czechoslovakia", events="germany.53 germany.122"),
            _m("justification", "justification d'un but take_state contre la Tchécoslovaquie")),
              note="la Tchécoslovaquie est garantie par la France et la Roumanie au départ (lu)"),
        _n("g_pologne", "Guerre contre la Pologne", "guerre", target="POL", means=(
            _m("focus", "danzig_or_war : événement germany.86, la Pologne cède (.a) ou refuse (.b) puis germany.88",
               "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss reassert_eastern_claims danzig_or_war",
               events="germany.86 germany.87 germany.88"),
            _m("evenement", "danzig_for_slovakia : germany.80.b, la Pologne refuse, but take_state_focus sur Dantzig",
               "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss demand_sudetenland first_vienna_award "
               "fate_of_czechoslovakia danzig_for_slovakia", events="germany.80 germany.82"),
            _m("justification", "justification précoce d'un but take_state (250 jours à tension nulle)"),
            _m("appel", "la Pologne entre dans une guerre d'un allié (appel de faction)"),
            _m("focus", "branche monarchiste : GER_restore_eastern_imperial_possessions (will_lead_to_war_with = POL)",
               "oppose_hitler_ww tend_to_the_future_of_germany monarchist_sentiment revive_the_kaiserreich_ww return_of_the_kaiser_ww realpolitik restore_the_brest_litovsk_borders restore_eastern_imperial_possessions")),
              note="deux squelettes (retour du joueur) : par Dantzig dans l'arbre, ou justification tôt"),
        _n("g_france", "Guerre contre la France", "guerre", target="FRA", means=(
            _m("focus", "focus GER_war_with_france : but take_state_focus (état 28), prérequis around_maginot",
               "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss "
               "around_maginot war_with_france"),
            _m("focus", "focus GER_around_maginot : buts sur la Belgique, les Pays-Bas, le Luxembourg",
               "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss "
               "around_maginot"),
            _m("justification", "justification d'un but take_state contre la France"),
            _m("appel", "la France entre dans une guerre de la Pologne ou de la Tchécoslovaquie (garanties)"),
            _m("focus", "branche monarchiste : GER_reject_the_locarno_treaty (will_lead_to_war_with = FRA)",
               "oppose_hitler_ww tend_to_the_future_of_germany monarchist_sentiment revive_the_kaiserreich_ww return_of_the_kaiser_ww realpolitik demand_the_return_of_southern_jutland reject_the_locarno_treaty")),
              needs=(("g_pologne", "around_maginot exige danzig_or_war ou danzig_for_slovakia (focus)"),)),
        _n("g_benelux", "Guerre contre Belgique, Pays-Bas, Luxembourg", "guerre", target="BEL", means=(
            _m("focus", "focus GER_around_maginot : create_wargoal take_state_focus sur BEL, HOL, LUX (lu)",
               "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss "
               "around_maginot", events="mtg_germany.1"),
            _m("justification", "justification d'un but take_state contre la Belgique")),
              needs=(("g_pologne", "around_maginot exige un focus Dantzig"),)),
        _n("g_danemark_norvege", "Guerre contre le Danemark et la Norvège", "guerre", target="NOR", means=(
            _m("focus", "focus GER_operation_weserubung : buts take_state_focus (états 37 et 110)",
               "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss reassert_eastern_claims danzig_or_war "
               "operation_weserubung"),
            _m("justification", "justification d'un but take_state contre la Norvège")),
              needs=(("g_pologne", "available : états 10 et 85 contrôlés par l'Allemagne ou sa faction"),
                     ("g_royaume_uni", "available : has_war_with = ENG ou ENG inexistant (lu)"))),
        _n("g_royaume_uni", "Guerre contre le Royaume-Uni", "guerre", target="ENG", means=(
            _m("garantie", "garantie britannique de la Pologne : stratégie ENG_protect_poland_against_germany",
               strategy="ENG_protect_poland_against_germany", assume="fate_of_czechoslovakia",
               events="britain.14"),
            _m("focus", "GER_demand_slovenia : événement britain.14, le Royaume-Uni accepte ou rompt",
               "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss demand_slovenia",
               events="britain.14"),
            _m("justification", "justification d'un but take_state contre le Royaume-Uni"),
            _m("appel", "le Royaume-Uni entre dans une guerre d'un pays qu'il garantit (Belgique, Pologne, ...)")),
              note="aucun focus allemand ne déclare la guerre au Royaume-Uni ; operation_sea_lion l'exige déjà en guerre"),
        _n("g_invasion_royaume_uni", "Débarquement en Grande-Bretagne", "guerre", target="ENG",
           means=(_m("focus", "focus GER_operation_sea_lion (available : en guerre avec ENG, 1 M d'hommes)",
                     "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss "
                     "around_maginot war_with_france operation_sea_lion"),),
           needs=(("g_royaume_uni", "available : has_war_with = ENG"), ("g_france", "prérequis war_with_france ou invade_italy"))),
        _n("g_urss", "Guerre contre l'URSS", "guerre", target="SOV", means=(
            _m("focus", "focus GER_war_with_the_ussr : create_wargoal annex_everything, sans justification",
               "remilitarize_the_rhineland anti_comintern_pact war_with_the_ussr"),
            _m("justification", "justification d'un but take_state contre l'URSS"),
            _m("appel", "l'URSS entre dans une guerre d'un allié ou d'un pays qu'elle garantit"),
            _m("focus", "branche monarchiste : GER_strike_eastward (will_lead_to_war_with = SOV)",
               "oppose_hitler_ww tend_to_the_future_of_germany monarchist_sentiment revive_the_kaiserreich_ww return_of_the_kaiser_ww realpolitik restore_the_brest_litovsk_borders memel_ultimatum demand_lithuanian_integration "
               "establish_eastern_grand_duchies subduing_the_baltic_states strike_eastward")),
           note="l'URSS étant communiste, aucune règle de démocratie ne retient l'IA ; focus exclusif de alliance_with_the_ussr"),
        _n("g_italie", "Guerre contre l'Italie", "guerre", target="ITA", means=(
            _m("focus", "focus GER_invade_italy : create_wargoal annex_everything",
               "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss "
               "around_maginot invade_italy"),
            _m("justification", "justification d'un but take_state contre l'Italie"),
            _m("focus", "branche communiste : GER_liberate_italy (will_lead_to_war_with = ITA)",
               "oppose_hitler_ww tend_to_the_future_of_germany start_the_proletarian_revolution the_peoples_victory "
               "legacy_of_the_spartacus_league social_ownership liberate_austria liberate_italy")),
           note="exclusif de form_rome_berlin_axis"),
        _n("g_espagne", "Guerre contre l'Espagne", "guerre", target="SPR", means=(
            _m("focus", "focus GER_operation_felix : but sur l'Espagne",
               "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss demand_sudetenland first_vienna_award "
               "fate_of_czechoslovakia form_rome_berlin_axis operation_felix"),
            _m("justification", "justification d'un but take_state")),
           note="exclusif de alliance_with_spain"),
        _n("g_portugal", "Guerre contre le Portugal", "guerre", target="POR", means=(
            _m("focus", "focus GER_operation_isabella",
               "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss demand_sudetenland first_vienna_award "
               "fate_of_czechoslovakia form_rome_berlin_axis operation_felix operation_isabella"),
            _m("justification", "justification d'un but take_state"))),
        _n("g_yougoslavie", "Guerre contre la Yougoslavie", "guerre", target="YUG", means=(
            _m("focus", "focus GER_fate_of_yugoslavia (chaîne demand_slovenia)",
               "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss demand_slovenia first_ljubljana_award "
               "fate_of_yugoslavia", events="britain.14"),
            _m("justification", "justification d'un but take_state"))),
        _n("g_grece", "Guerre contre la Grèce", "guerre", target="GRE", means=(
            _m("focus", "focus GER_war_with_greece (available : seulement si la Grèce est déjà en guerre)",
               "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss demand_slovenia first_ljubljana_award "
               "fate_of_yugoslavia war_with_greece"),
            _m("justification", "justification d'un but take_state"))),
        _n("g_finlande", "Guerre ou alliance avec la Finlande", "guerre", target="FIN", means=(
            _m("focus", "focus GER_secure_finland : but annex_everything si la Finlande refuse",
               "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss reassert_eastern_claims danzig_or_war "
               "operation_weserubung secure_finland", events="wuw_GER_realpolitik.1"),
            _m("justification", "justification d'un but take_state"))),
        _n("g_suede", "Pression sur la Suède", "guerre", target="SWE", means=(
            _m("focus", "focus GER_demands_to_sweden",
               "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss reassert_eastern_claims danzig_or_war "
               "operation_weserubung demands_to_sweden"),
            _m("justification", "justification d'un but take_state"))),
        _n("g_suisse", "Guerre contre la Suisse", "guerre", target="SWI", means=(
            _m("focus", "focus GER_operation_tannenbaum : but take_state_focus",
               "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss "
               "around_maginot war_with_france operation_tannenbaum"),
            _m("justification", "justification d'un but take_state (875 jours lus, multiplicateurs de la Suisse)"))),
        _n("g_baltes", "Guerre contre les États baltes", "guerre", target="LAT", means=(
            _m("focus", "focus GER_expand_claims_in_baltic : buts take_state_focus sur les États baltes",
               "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss reassert_eastern_claims "
               "expand_claims_in_baltic"),
            _m("focus", "focus GER_reassert_eastern_claims : revendication de Memel (événement baltic.4)",
               "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss reassert_eastern_claims",
               events="baltic.4"),
            _m("justification", "justification d'un but take_state"))),
        _n("g_irlande", "Opération Vert (Irlande)", "guerre", target="IRE", means=(
            _m("focus", "focus GER_operation_green",
               "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss "
               "around_maginot war_with_france operation_sea_lion operation_green"),
            _m("justification", "justification d'un but take_state"))),
        _n("g_etats_unis", "Guerre contre les États-Unis", "guerre", target="USA", means=(
            _m("focus", "focus GER_crossing_the_atlantic (suite de operation_sea_lion)",
               "remilitarize_the_rhineland reorganize_the_wehrmacht anschluss "
               "around_maginot war_with_france operation_sea_lion crossing_the_atlantic"),
            _m("justification", "justification d'un but take_state contre les États-Unis"),
            _m("appel", "les États-Unis entrent dans une guerre d'un allié (Royaume-Uni)"),
            _m("focus", "branche communiste : GER_wage_war_on_capitalism (will_lead_to_war_with = USA)",
               "oppose_hitler_ww tend_to_the_future_of_germany start_the_proletarian_revolution the_peoples_victory "
               "legacy_of_the_spartacus_league social_ownership liberate_austria spark_the_flame_of_revolution "
               "support_the_proletarian_uprising strengthen_the_proletarian_international liberate_italy "
               "the_end_to_fascist_europe red_europe root_out_imperialism align_south_america wage_war_on_capitalism")),
           needs=(("g_royaume_uni", "prérequis operation_sea_lion"),)),
        _n("g_turquie", "Turquie : protectorat (après guerre à l'est)", "guerre", target="TUR", means=(
            _m("focus", "focus GER_puppet_turkey (branche alliance avec l'URSS)",
               "remilitarize_the_rhineland reorganize_the_wehrmacht molotov_ribbentrop_pact treaty_with_the_ussr "
               "alliance_with_the_ussr puppet_turkey"),
            _m("justification", "justification d'un but take_state"))),
    ]
    return w


def _allies():
    a = []
    a += [
        _n("a_italie", "Italie", "allie", target="ITA", focuses="remilitarize_the_rhineland reorganize_the_wehrmacht "
           "anschluss demand_sudetenland first_vienna_award fate_of_czechoslovakia form_rome_berlin_axis",
           partner="ITA_pact_of_steel ITA_german_military_cooperation ITA_treaty_with_germany",
           note="Allemagne : form_rome_berlin_axis ; Italie : pacte d'Acier par son propre focus (choix de l'IA)"),
        _n("a_japon", "Japon", "allie", target="JAP", focuses="remilitarize_the_rhineland anti_comintern_pact befriend_japan",
           events="wuw_GER_diplomacy.90", partner="JAP_sea_tripartite_pact",
           note="le Japon entre dans une faction par son focus ; le pacte tripartite n'est pas un focus allemand"),
        _n("a_hongrie", "Hongrie", "allie", target="HUN", focuses="remilitarize_the_rhineland reorganize_the_wehrmacht "
           "anschluss demand_sudetenland first_vienna_award", decisions="GER_exploit_the_gombos_treaty",
           events="germany.51", partner="HUN_join_axis HUN_trade_deal_with_germany",
           note="premier arbitrage de Vienne ; la Hongrie rejoint par HUN_join_axis (available lu avec GER chef de faction fasciste)"),
        _n("a_roumanie", "Roumanie", "allie", target="ROM", focuses="remilitarize_the_rhineland reorganize_the_wehrmacht "
           "anschluss demand_sudetenland first_vienna_award fate_of_czechoslovakia "
           "subjugate_romanian_economy", events="wuw_GER_diplomacy.111",
           partner="ROM_join_axis ROM_romanian_axis_membership ROM_align_with_germany"),
        _n("a_bulgarie", "Bulgarie", "allie", target="BUL", focuses="remilitarize_the_rhineland",
           decisions="GER_invite_to_faction_decision", partner="BUL_join_the_tripartite_pact BUL_approach_germany",
           note="aucun focus allemand ne vise la Bulgarie : seul l'invitation de faction (branche Mitteleuropa, sway_the_balkans) et son focus"),
        _n("a_espagne", "Espagne", "allie", target="SPA", focuses="remilitarize_the_rhineland reorganize_the_wehrmacht "
           "anschluss demand_sudetenland first_vienna_award fate_of_czechoslovakia form_rome_berlin_axis "
           "alliance_with_spain", partner="SPA_join_the_axis SPA_fascist_economic_aid"),
        _n("a_finlande", "Finlande", "allie", target="FIN", focuses="remilitarize_the_rhineland reorganize_the_wehrmacht "
           "anschluss reassert_eastern_claims danzig_or_war operation_weserubung secure_finland",
           events="wuw_GER_realpolitik.1", partner="FIN_join_axis FIN_cooperation_with_germany"),
        _n("a_yougoslavie", "Yougoslavie", "allie", target="YUG", focuses="remilitarize_the_rhineland reorganize_the_wehrmacht "
           "anschluss demand_slovenia", partner="YUG_join_axis", events="britain.14"),
        _n("a_turquie", "Turquie", "allie", target="TUR", focuses="remilitarize_the_rhineland anti_comintern_pact "
           "war_with_the_ussr befriend_turkey", partner="TUR_join_the_axis"),
        _n("a_pologne_participation", "Pologne alliée contre l'URSS", "allie", target="POL",
           focuses="remilitarize_the_rhineland reorganize_the_wehrmacht anschluss demand_sudetenland first_vienna_award "
           "fate_of_czechoslovakia danzig_for_slovakia befriend_poland",
           decisions="GER_request_polish_war_participation", events="wtt_germany.65"),
    ]
    return a


NODES = {x.id: x for x in _nodes() + _wars() + _allies()}


# ------------------------------------------------------------------------------------------ squelettes

@dataclass(frozen=True)
class Skeleton:
    id: str
    label: str
    nodes: tuple                   # nœuds choisis (économie, politique, diplomatie, alliés)
    wars: tuple                    # guerres dans l'ordre
    how: tuple                     # (guerre, indice du moyen) ; 0 par défaut
    interest: int                  # 1 à 5 ; estimation à valider
    interest_why: str
    horizon: int = 1947            # dernière année à simuler


ECO = ("eco_croissance", "eco_industrie_croissance")
BASE = ("pol_historique", "arm_reorganisation", "dip_anschluss", "dip_sudetes", "dip_vienne", "dip_fin_tchecoslovaquie")
SKELETONS = (
    Skeleton("S1", "Historique : Pologne par Dantzig, France, Royaume-Uni, pacte puis URSS",
             ECO + BASE + ("dip_memel", "dip_pacte_molotov", "dip_traite_urss", "dip_axe_rome_berlin", "dip_japon",
                           "dip_roumanie", "a_italie", "a_hongrie", "a_roumanie", "a_japon", "mer_sous_marins", "arm_panzer"),
             ("g_pologne", "g_france", "g_benelux", "g_royaume_uni", "g_urss"),
             (("g_pologne", 0), ("g_france", 0), ("g_benelux", 0), ("g_royaume_uni", 0), ("g_urss", 0)), 5,
             "reproduit le mod ; atteint les deux cibles de la victoire ; ordre lu dans les plans de l'IA"),
    Skeleton("S2", "Sans pacte : pacte anti-soviétique, URSS avant le Royaume-Uni",
             ECO + BASE + ("dip_memel", "dip_anti_komintern", "dip_pacte_anti_sovietique", "dip_axe_rome_berlin", "a_italie",
                           "a_hongrie", "dip_japon", "a_japon", "arm_panzer"),
             ("g_pologne", "g_france", "g_urss", "g_royaume_uni"),
             (("g_pologne", 0), ("g_france", 0), ("g_urss", 0), ("g_royaume_uni", 0)), 4,
             "supprime le front est après l'Ouest ; exclusif du pacte (lu)"),
    Skeleton("S3", "Pologne précoce par justification, avant fate_of_czechoslovakia",
             ECO + ("pol_historique", "arm_reorganisation", "dip_anschluss", "dip_memel", "dip_pacte_molotov", "arm_panzer"),
             ("g_pologne", "g_france", "g_royaume_uni", "g_urss"),
             (("g_pologne", 2), ("g_france", 2), ("g_royaume_uni", 0), ("g_urss", 0)), 4,
             "la stratégie d'IA qui protège la Pologne ne s'active qu'après fate_of_czechoslovakia (lu) ; coût en PP et en tension"),
    Skeleton("S4", "Dantzig sans guerre (danzig_for_slovakia) : la Pologne cède",
             ECO + BASE + ("dip_dantzig_diplomatie", "dip_roumanie", "dip_axe_rome_berlin", "a_italie", "a_hongrie",
                           "a_roumanie", "a_pologne_participation"),
             ("g_france", "g_benelux", "g_royaume_uni", "g_urss"),
             (("g_france", 0), ("g_benelux", 0), ("g_royaume_uni", 0), ("g_urss", 0)), 3,
             "Pologne alliée contre l'URSS ; dépend du choix de l'IA polonaise (germany.80)"),
    Skeleton("S5", "France d'abord par justification, Pologne ensuite",
             ECO + ("pol_historique", "arm_reorganisation", "dip_anschluss", "dip_memel", "dip_pacte_molotov", "arm_panzer"),
             ("g_france", "g_pologne", "g_royaume_uni", "g_urss"),
             (("g_france", 2), ("g_pologne", 2), ("g_royaume_uni", 0), ("g_urss", 0)), 3,
             "frontière de l'Ouest d'abord ; la France garantit la Tchécoslovaquie, la Roumanie, la Yougoslavie au départ (lu)"),
    Skeleton("S6", "Alliance avec l'URSS, puis rupture",
             ECO + BASE + ("dip_memel", "dip_pacte_molotov", "dip_traite_urss", "dip_alliance_urss", "dip_axe_rome_berlin", "a_italie"),
             ("g_pologne", "g_france", "g_royaume_uni"),
             (("g_pologne", 0), ("g_france", 0), ("g_royaume_uni", 0)), 2,
             "l'alliance exclut war_with_the_ussr (lu) : la capitulation de l'URSS exigerait une rupture, non évaluée"),
    Skeleton("S7", "Italie envahie au lieu de l'Axe",
             ECO + ("pol_historique", "arm_reorganisation", "dip_anschluss", "dip_sudetes", "dip_vienne", "dip_fin_tchecoslovaquie",
                    "dip_memel", "dip_pacte_molotov"),
             ("g_pologne", "g_france", "g_italie", "g_royaume_uni", "g_urss"),
             (("g_pologne", 0), ("g_france", 0), ("g_italie", 0), ("g_royaume_uni", 0), ("g_urss", 0)), 2,
             "exclusif de l'Axe (lu) ; perd un allié, gagne la Méditerranée"),
    Skeleton("S8", "Balkans et Méditerranée : Slovénie, Yougoslavie, Grèce",
             ECO + ("pol_historique", "arm_reorganisation", "dip_anschluss", "dip_memel", "dip_pacte_molotov"),
             ("g_yougoslavie", "g_grece", "g_pologne", "g_france", "g_royaume_uni"),
             (("g_yougoslavie", 0), ("g_grece", 0), ("g_pologne", 2), ("g_france", 2), ("g_royaume_uni", 0)), 2,
             "demand_slovenia force le Royaume-Uni à choisir (britain.14) ; ouvre le Royaume-Uni plus tôt"),
    Skeleton("S9", "Japon et pacte anti-Komintern : URSS avant la France",
             ECO + ("pol_historique", "arm_reorganisation", "dip_anschluss", "dip_anti_komintern", "dip_japon", "a_japon",
                    "dip_pacte_anti_sovietique"),
             ("g_pologne", "g_urss", "g_france", "g_royaume_uni"),
             (("g_pologne", 2), ("g_urss", 0), ("g_france", 2), ("g_royaume_uni", 0)), 3,
             "URSS avant la France : risque de deux fronts, à évaluer"),
    Skeleton("S10", "Nord : Scandinavie, Finlande, domination navale",
             ECO + BASE + ("dip_memel", "dip_pacte_molotov", "mer_plan_z", "mer_sous_marins",
                           "dip_axe_rome_berlin"),
             ("g_pologne", "g_france", "g_danemark_norvege", "g_finlande", "g_royaume_uni", "g_urss"),
             (("g_pologne", 0), ("g_france", 0), ("g_danemark_norvege", 0), ("g_finlande", 0), ("g_royaume_uni", 0),
              ("g_urss", 0)), 3,
             "bases atlantiques ; Weserübung exige la guerre avec le Royaume-Uni (lu)"),
    Skeleton("S11", "Branche monarchiste : Mitteleuropa, Locarno rejeté",
             ("pol_monarchie_kaiserreich", "mit_mitteleuropa", "mit_autriche_guerre", "mit_est", "mit_ouest"),
             ("g_autriche", "g_france", "g_pologne", "g_urss"),
             (("g_autriche", 2), ("g_france", 4), ("g_pologne", 4), ("g_urss", 3)), 2,
             "exige un changement de gouvernement (guerre civile ou popularité) non simulé"),
    Skeleton("S12", "Branche communiste : Europe rouge, traité avec l'URSS",
             ("pol_communiste", "com_autriche", "com_italie", "com_traite_urss", "com_europe_rouge"),
             ("g_italie", "g_etats_unis"), (("g_italie", 2), ("g_etats_unis", 3)), 1,
             "le traité de défense avec l'URSS est contraire à la capitulation de l'URSS : estimation"),
    Skeleton("S13", "Branche démocratique : Weltpolitik et pacte anglo-germanique",
             ("pol_democratie", "mit_weltpolitik_entente"), (), (), 1,
             "estimation : le pacte anglo-germanique est contraire à la capitulation du Royaume-Uni"),
)


# ------------------------------------------------------------------------------------------ évaluation

@dataclass
class Verdict:
    status: str
    reasons: list = field(default_factory=list)
    date: str = ""

    def worse(self, other):
        return self if RANK[self.status] >= RANK[other.status] else other


def best(verdicts):
    """Le meilleur des verdicts (un moyen suffit)."""
    return min(verdicts, key=lambda v: RANK[v.status]) if verdicts else Verdict(UNEVALUATED, ["aucun moyen"])


class Atlas:
    """Évalue le catalogue sur un monde de départ (hoi.setup.new_world), sans jouer de partie."""

    def __init__(self, w=None):
        if w is None:
            from .setup import new_world
            w = new_world()
        self.w = w
        self.g = w.countries["GER"]
        self.tree = w.c.trees[self.g.tree]["focuses"]
        self.groups, self.excl = {}, {}
        for name, body in self.tree.items():
            self.groups[name] = [[x for _, x in items(v, "focus")] for k, v in items(body) if k == "prerequisite"]
            self.excl[name] = {x for k, v in items(body) if k == "mutually_exclusive" for _, x in items(v, "focus")}
        for a in list(self.excl):                         # exclusion symétrique
            for b in self.excl[a]:
                self.excl.setdefault(b, set()).add(a)
        ctx = Ctx(w, self.g)
        self.hidden = {n for n, b in self.tree.items() if self.permanent_false(ctx, get(b, "allow_branch"))}
        self._days, self._solve, self._status = {}, {}, {}
        self._decision_index = None

    # ---- lecture
    def body(self, name):
        return self.tree.get(name) or self.w.c.focus_index.get(name)

    def days(self, name):
        if name not in self._days:
            from . import focus as focuses
            self._days[name] = focuses.duration(self.w, self.g, name)
        return self._days[name]

    @staticmethod
    def permanent_false(ctx, block):
        """Texte de la première condition de `block` qui est fausse et que rien ne peut changer, ou None."""
        for k, op, v in block or []:
            if k in PERMANENT and safe_check(ctx, [(k, op, v)]) is False:
                return _text([(k, op, v)])
            if k in ("NOT", "NOR") and isinstance(v, list) and v and all(kk in PERMANENT for kk, _, _ in v) \
                    and safe_check(ctx, [(k, op, v)]) is False:
                return _text([(k, op, v)])
        return None

    @contextlib.contextmanager
    def assumed(self, done=(), date=None):
        """Suppose faits des focus allemands et fixe la date, puis remet l'état d'avant."""
        old_done, old_date = dict(self.g.done), self.w.date
        for n in done:
            self.g.done.setdefault(n, self.w.date)
        if date is not None:
            self.w.date = date
        try:
            yield
        finally:
            self.g.done.clear()
            self.g.done.update(old_done)
            self.w.date = old_date

    # ---- structure : prérequis et exclusivités
    def solve(self, goals):
        """Ensemble le moins long de focus qui contient les buts, clos par les prérequis, sans exclusion ; None sinon."""
        key = tuple(sorted(set(goals)))
        if key in self._solve:
            return self._solve[key]
        found = [None, float("inf")]

        def rec(pending, chosen, cost):
            if cost >= found[1]:
                return
            if not pending:
                found[0], found[1] = chosen, cost
                return
            f, rest = pending[0], pending[1:]
            if f in chosen:
                return rec(rest, chosen, cost)
            if f not in self.tree or f in self.hidden or self.excl.get(f, set()) & chosen:
                return
            new = chosen | {f}
            open_groups = []
            for group in self.groups[f]:
                visible = [x for x in group if x not in self.hidden]
                if not any(x in new for x in group):
                    open_groups.append(visible)
            if any(not g for g in open_groups):
                return
            for combo in itertools.product(*open_groups):
                rec(list(combo) + rest, new, cost + self.days(f))

        rec(list(key), frozenset(), 0)
        self._solve[key] = found[0]
        return found[0]

    def unreachable_reason(self, goals):
        """Pourquoi `solve` échoue : le premier but caché ou absent, sinon les exclusions en cause."""
        for f in goals:
            if f not in self.tree:
                return f"{f} absent de l'arbre allemand"
            if f in self.hidden:
                return f"{f} caché : {self.permanent_false(Ctx(self.w, self.g), get(self.tree[f], 'allow_branch'))}"
        for f in goals:
            if self.solve([f]) is None:
                return f"{f} sans chaîne de prérequis atteignable"
        for a, b in itertools.combinations(goals, 2):
            if b in self.excl.get(a, ()):
                return f"{a} et {b} s'excluent (mutually_exclusive)"
        chain = set()
        for f in goals:
            chain |= self.solve([f]) or set()
        pairs = sorted((a, b) for a in chain for b in self.excl.get(a, ()) if b in chain and a < b)
        return "exclusions entre prérequis : " + ", ".join(f"{a} / {b}" for a, b in pairs[:4]) if pairs else \
            "aucune chaîne compatible"

    def ancestors(self, name, chain):
        out, todo = set(), [name]
        while todo:
            f = todo.pop()
            for group in self.groups.get(f, ()):
                for x in group:
                    if x in chain and x not in out:
                        out.add(x)
                        todo.append(x)
        return out

    # ---- disponibilité d'un focus
    def focus_status(self, name, done=(), country=None):
        """Verdict d'un focus : `available` et `allow_branch` évalués à plusieurs dates, prérequis supposés faits."""
        key = (name, frozenset(done), country)
        if key in self._status:
            return self._status[key]
        body = self.body(name)
        if country and country not in self.w.countries:
            self._status[key] = Verdict(UNEVALUATED, [f"{country} n'existe pas au départ (créé en cours de partie)"])
            return self._status[key]
        root = self.w.countries[country] if country else self.g
        if body is None:
            out = Verdict(IMPOSSIBLE, [f"{name} absent des fichiers"])
        else:
            branch, avail = get(body, "allow_branch"), get(body, "available", [])
            ctx0 = Ctx(self.w, root)
            fixed = self.permanent_false(ctx0, branch) or self.permanent_false(ctx0, avail)
            if fixed:
                out = Verdict(IMPOSSIBLE, [f"{name} : condition permanente fausse ({fixed})"])
            else:
                out = self._by_dates(name, branch, avail, done if root is self.g else (), root)
        self._status[key] = out
        return out

    def _by_dates(self, name, branch, avail, done, root):
        least, least_atoms = None, None
        for d in DATES:
            with self.assumed(done, d):
                ctx = Ctx(self.w, root)
                b = True if not branch else safe_check(ctx, branch)
                a = True if not avail else safe_check(ctx, avail)
                if b is True and a is True:
                    return Verdict(POSSIBLE, [], d.isoformat())
                atoms = []
                for src, block in (("allow_branch", branch), ("available", avail)):
                    for group in atom_groups(block or []):
                        r = safe_check(ctx, group)
                        if r is not True:
                            atoms.append((src, _text(group), r))
                if not atoms:                       # chaque morceau est vrai mais l'ensemble ne l'est pas
                    atoms.append(("available", _text(avail or branch), a if a is not True else b))
            if least is None or len(atoms) < len(least_atoms):
                least, least_atoms = d, atoms
        reasons = [f"{src} {'faux' if r is False else 'non évalué'} : {t[:160]}" for src, t, r in least_atoms]
        return Verdict(UNEVALUATED, [f"{name} : " + " ; ".join(reasons)], f"meilleur {least.isoformat()}")

    # ---- verdict d'un ensemble de focus
    def verdict_focuses(self, goals):
        goals = list(goals)
        chain = self.solve(goals)
        if chain is None:
            return Verdict(IMPOSSIBLE, [self.unreachable_reason(goals)])
        result = Verdict(POSSIBLE)
        for f in sorted(chain, key=lambda x: (self.days(x), x)):
            v = self.focus_status(f, self.ancestors(f, chain))
            if v.status != POSSIBLE:
                result = Verdict(result.worse(v).status, result.reasons + v.reasons)
        if result.status == POSSIBLE:
            result.date = max(self.focus_status(f, self.ancestors(f, chain)).date for f in chain)
        return result

    # ---- moyens d'entrer en guerre
    def strategy_enabled(self, name, assume=()):
        body = self.w.c.strategies[name]
        owner = next((v for k, _, v in get(body, "allowed", []) if k == "original_tag"), "ENG")
        with self.assumed(assume):
            ctx = Ctx(self.w, owner)
            return safe_check(ctx, get(body, "enable", [])), _text(get(body, "enable", []))

    def justification(self, target):
        why = justify.refusal(self.w, "GER", target, "take_state")
        if why:
            return None, why
        out = {}
        for tension in (0.0, 50.0):
            old = self.w.tension
            self.w.tension = tension
            try:
                out[tension] = justify.days(self.w, "GER", target, "take_state")
            finally:
                self.w.tension = old
        return out, None

    def means_verdict(self, node, m):
        if m.kind == "focus":
            return self.verdict_focuses(m.focuses)
        if m.kind == "justification":
            days, why = self.justification(node.target)
            if days is None:
                return Verdict(UNEVALUATED, [f"refus lu au départ : {why}"])
            return Verdict(POSSIBLE, [f"{days[0.0]} jours à tension nulle, {days[50.0]} à tension 50 (hoi.justify)"], "1936-01-01")
        if m.kind == "evenement":
            v = self.verdict_focuses(m.focuses)
            if v.status == IMPOSSIBLE:
                return v
            return Verdict(UNEVALUATED, v.reasons + ["réponse de l'IA adverse (ai_chance) lue, non jouée"])
        if m.kind == "garantie":
            now, _ = self.strategy_enabled(m.strategy)
            later, _ = self.strategy_enabled(m.strategy, m.assume)
            return Verdict(UNEVALUATED, [f"{m.strategy} : enable = {now} au départ, {later} après {', '.join(m.assume)} ; "
                                         f"l'IA déclare ou non, non jouée"])
        faction = self.w.faction_of("GER")
        members = sorted(faction.members) if faction else []
        return Verdict(UNEVALUATED, [f"appel de faction : au départ la faction de GER compte {members}"])

    def node_verdict(self, node):
        if node.kind == "guerre":
            return best([self.means_verdict(node, m) for m in node.means])
        return self.verdict_focuses(node.ger)

    def partner_verdict(self, node):
        """Focus du partenaire d'un allié, évalués avec le partenaire comme racine (l'IA les choisit)."""
        return {f: self.focus_status(f, (), country=node.target) for f in node.partner}

    # ---- ce que les fichiers disent d'un focus
    def reads(self, focus):
        """Effets lus dans les récompenses d'un focus : buts de guerre, événements, factions, annexions, guerre exigée."""
        body = self.body(focus)
        blocks = get(body, "completion_reward", []) + get(body, "select_effect", [])
        goals = [v for _, v in scan(blocks, ("create_wargoal",)) if isinstance(v, list)]
        wargoals = sorted({f"{get(v, 'type')}->{get(v, 'target')}" for v in goals})
        events = set()
        for _, v in scan(blocks, ("country_event", "news_event")):
            ident = get(v, "id") if isinstance(v, list) else v
            if ident:
                events.add(ident)
        return dict(wargoals=wargoals, events=sorted(events),
                    factions=sorted({str(v) for _, v in scan(blocks, ("add_to_faction",))}),
                    annex=sorted({str(get(v, "target")) for _, v in scan(blocks, ("annex_country",)) if isinstance(v, list)}),
                    expire0=any(get(v, "expire") == "0" for v in goals), leads_to=get(body, "will_lead_to_war_with"),
                    needs_war=sorted(set(positive_wars(get(body, "available", [])))), bypass=get(body, "bypass") is not None)

    def war_events(self, focus, depth=3):
        """Événements atteignables depuis un focus dont une option crée un but de guerre, annexe ou déclare la guerre."""
        seen, todo, out = set(), [(e, 1) for e in self.reads(focus)["events"]], {}
        while todo:
            ident, d = todo.pop()
            if ident in seen or ident not in self.w.c.events:
                continue
            seen.add(ident)
            body = self.w.c.events[ident][1]
            hits = scan(body, EFFECT_KEYS)
            if hits:
                out[ident] = sorted({k for k, _ in hits})
            if d < depth:
                for _, v in scan(body, ("country_event", "news_event")):
                    nxt = get(v, "id") if isinstance(v, list) else v
                    if nxt:
                        todo.append((nxt, d + 1))
        return out

    def decisions_of(self, focus):
        """Décisions dont `visible`, `available`, `allowed` ou `target_trigger` nomme ce focus."""
        if self._decision_index is None:
            index, pattern = {}, re.compile(r"GER_[A-Za-z0-9_]+")
            for dec, (_, body) in self.w.c.decisions.items():
                src = " ".join(_text(get(body, k, [])) for k in ("visible", "available", "allowed", "target_trigger"))
                for f in set(pattern.findall(src)):
                    index.setdefault(f, []).append(dec)
            self._decision_index = index
        return sorted(self._decision_index.get(focus, ()))

    # ---- exclusivités entre nœuds
    def exclusive(self, a, b):
        """(vrai, [(focus de A, focus de B), ...]) si les deux nœuds-focus ne peuvent pas être pris dans la même partie."""
        ga, gb = NODES[a].ger, NODES[b].ger
        if not ga or not gb or a == b:
            return False, []
        ca, cb = self.solve(ga), self.solve(gb)
        if ca is None or cb is None:
            return False, []
        pairs = sorted((x, y) for x in ca for y in cb if y in self.excl.get(x, ()))
        if not pairs or self.solve(ga + gb) is not None:
            return False, []
        return True, pairs

    def exclusions(self):
        ids = [i for i, n in NODES.items() if n.ger and n.kind != "guerre"]
        return [(a, b, pairs) for a, b in itertools.combinations(ids, 2) for ok, pairs in [self.exclusive(a, b)] if ok]

    def exclusion_groups(self):
        """{(focus, focus) : (nœuds du premier côté, nœuds du second)} : les exclusivités regroupées par couple de focus."""
        groups = {}
        for a, b, pairs in self.exclusions():
            x, y = pairs[0]
            if x > y:
                x, y, a, b = y, x, b, a
            left, right = groups.setdefault((x, y), (set(), set()))
            left.add(a)
            right.add(b)
        return groups

    # ---- squelettes
    def skeleton_goals(self, s):
        goals = []
        for i in s.nodes:
            goals += list(NODES[i].ger)
        how = dict(s.how)
        for war in s.wars:
            m = NODES[war].means[how.get(war, 0)]
            if m.kind == "focus":
                goals += list(m.focuses)
        return goals

    def skeleton_verdict(self, s):
        verdicts = {i: self.node_verdict(NODES[i]) for i in s.nodes}
        how = dict(s.how)
        for war in s.wars:
            verdicts[war] = self.means_verdict(NODES[war], NODES[war].means[how.get(war, 0)])
        goals = self.skeleton_goals(s)
        out = Verdict(POSSIBLE)
        if self.solve(goals) is None:
            out = Verdict(IMPOSSIBLE, [self.unreachable_reason(goals)])
        for i, v in verdicts.items():
            if v.status == IMPOSSIBLE and out.status != IMPOSSIBLE:
                out = Verdict(IMPOSSIBLE, [f"{i} : " + "; ".join(v.reasons[:1])])
        loose = [i for i, v in verdicts.items() if v.status == UNEVALUATED]
        if out.status == POSSIBLE and loose:
            out = Verdict(UNEVALUATED, [f"{len(loose)} nœuds non évalués sur {len(verdicts)} : {', '.join(loose[:6])}"
                                        + (" ..." if len(loose) > 6 else "")])
        return out, verdicts

    # ---- validation des références
    def validate(self):
        """Références du catalogue absentes des fichiers (liste vide si tout existe)."""
        c, errors = self.w.c, []
        for n in NODES.values():
            errors += [f"{n.id} : focus {f}" for f in n.ger if f not in self.tree]
            errors += [f"{n.id} : décision {d}" for d in n.decisions if d not in c.decisions]
            errors += [f"{n.id} : événement {e}" for e in n.events if e not in c.events]
            errors += [f"{n.id} : focus du partenaire {f}" for f in n.partner if f not in c.focus_index]
            errors += [f"{n.id} : prérequis {o}" for o, _ in n.needs if o not in NODES]
            for m in n.means:
                errors += [f"{n.id} : moyen {m.kind} focus {f}" for f in m.focuses if f not in self.tree]
                errors += [f"{n.id} : moyen {m.kind} événement {e}" for e in m.events if e not in c.events]
                errors += [f"{n.id} : moyen {m.kind} décision {d}" for d in m.decisions if d not in c.decisions]
                if m.strategy and m.strategy not in c.strategies:
                    errors.append(f"{n.id} : stratégie {m.strategy}")
        for s in SKELETONS:
            errors += [f"{s.id} : nœud {i}" for i in s.nodes + s.wars if i not in NODES]
            errors += [f"{s.id} : moyen {w} {k}" for w, k in s.how if w not in NODES or k >= len(NODES[w].means)]
        return errors

    # ---- exploits
    def exploits(self):
        """(retenus, écartés). Un exploit est retenu si sa règle est retrouvée ET vérifiée dans les fichiers."""
        c, kept, dropped = self.w.c, [], []
        nd, nf = c.defines["NDiplomacy"], c.defines["NFocus"]
        credits = [f for f in self.tree if self.reads(f)["expire0"]]
        kept.append(("X1", "But de guerre qui n'expire jamais : prendre le focus tôt, déclarer à la date voulue",
                     "`create_wargoal ... expire = 0` dans la récompense de " + ", ".join(
                         f.replace("GER_", "") for f in credits[:8]) + f" ({len(credits)} focus allemands)", bool(credits)))
        base = justify.days(self.w, "GER", "FRA")
        factor = 1 + nd["WARGOAL_VERSUS_MAJOR_AT_WAR_REDUCTION"]
        kept.append(("X2", f"Justifier contre une grande puissance déjà en guerre : durée × {factor:.2f}",
                     f"NDiplomacy WARGOAL_VERSUS_MAJOR_AT_WAR_REDUCTION = {nd['WARGOAL_VERSUS_MAJOR_AT_WAR_REDUCTION']} "
                     f"(hoi.justify.days : {base} j contre la France en paix, environ {round(base * factor)} j si elle est en guerre)",
                     nd["WARGOAL_VERSUS_MAJOR_AT_WAR_REDUCTION"] < 0))
        kept.append(("X3", "Justifier en série et non en parallèle : chaque autre but ou guerre multiplie la durée",
                     f"NDiplomacy WARGOAL_PER_JUSTIFY_AND_WAR_COST_FACTOR = {nd['WARGOAL_PER_JUSTIFY_AND_WAR_COST_FACTOR']} "
                     "par autre pays visé ou en guerre", nd["WARGOAL_PER_JUSTIFY_AND_WAR_COST_FACTOR"] > 1))
        kept.append(("X4", "Justifier quand la tension mondiale est haute : durée × (1 + facteur × tension / 100)",
                     f"NDiplomacy WARGOAL_WORLD_TENSION_REDUCTION = {nd['WARGOAL_WORLD_TENSION_REDUCTION']} ; "
                     "tension ajoutée par `add_named_threat` des focus (lu dans leurs récompenses)",
                     nd["WARGOAL_WORLD_TENSION_REDUCTION"] < 0))
        kept.append(("X5", "Ne pas laisser l'arbre vide plus de 10 jours : la progression non utilisée est conservée jusque là",
                     f"NFocus MAX_SAVED_FOCUS_PROGRESS = {nf['MAX_SAVED_FOCUS_PROGRESS']}", nf["MAX_SAVED_FOCUS_PROGRESS"] > 0))
        start, _ = self.strategy_enabled("ENG_protect_poland_against_germany")
        after, text = self.strategy_enabled("ENG_protect_poland_against_germany", ("GER_fate_of_czechoslovakia",))
        dated = [k for k, _, v in c.history["ENG"] if k and re.match(r"\d{4}\.\d+\.\d+", k) and isinstance(v, list)
                 and any(kk == "give_guarantee" and vv == "POL" for kk, _, vv in v)]
        kept.append(("X6", "Fenêtre sans garantie britannique de la Pologne : avant GER_fate_of_czechoslovakia et avant "
                           f"{dated[0] if dated else '?'}",
                     f"stratégie ENG_protect_poland_against_germany : enable = {start} au départ, {after} après "
                     f"GER_fate_of_czechoslovakia (`{text[:110]}`) ; `give_guarantee = POL` dans le bloc daté "
                     f"{dated[0] if dated else '?'} de history/countries/ENG", start is False and after is True and bool(dated)))
        ussr = self.body("GER_war_with_the_ussr")
        kept.append(("X7", "Guerre à l'URSS sans justification ni condition de force",
                     f"GER_war_with_the_ussr : available = `{_text(get(ussr, 'available', []))}`, prérequis anti_comintern_pact, "
                     f"but annex_everything expire = 0 ; chaîne de {len(self.solve(['GER_war_with_the_ussr']))} focus",
                     _text(get(ussr, "available", [])) == "is_subject = no"))
        dropped += [
            ("D1", "Un focus `bypass` compte comme fait pour les prérequis suivants",
             "les fichiers donnent la condition `bypass` mais aucun texte du jeu sur son effet ; hoi/focus.py ne l'applique "
             "qu'au focus en cours et sans récompense"),
            ("D2", "Relancer un focus pour répéter son `select_effect` (par exemple l'événement autrichien du focus Anschluss)",
             "aucune règle lue sur la répétition du select_effect après annulation"),
            ("D3", "Les effets de script (focus, événements) ignorent les règles d'entrée de faction",
             "citée par hoi/factions.ASSUMPTIONS comme « documentation du dossier », mais common/factions/_documentation.md "
             "ne la contient pas"),
            ("D4", "Provoquer volontairement un refus d'événement de l'IA par ses `ai_chance`",
             "dépend d'un tirage de l'IA ; aucune règle déterministe"),
        ]
        return kept, dropped

    # ---- ordre des guerres
    def war_orders(self, wars=("g_pologne", "g_france", "g_danemark_norvege", "g_royaume_uni", "g_urss", "g_italie")):
        """Nombre d'ordres de ces guerres compatibles avec les `needs` (prérequis lus), et un exemple."""
        ok = []
        for order in itertools.permutations(wars):
            pos = {w: i for i, w in enumerate(order)}
            if all(pos[o] < pos[w] for w in order for o, _ in NODES[w].needs if o in pos):
                ok.append(order)
        return len(ok), (ok[0] if ok else ())


# ------------------------------------------------------------------------------------------ rapport

def _cell(text, n=150):
    return str(text).replace("|", "/").replace("\n", " ")[:n]


def render(a):
    short = lambda xs: ", ".join(x.replace("GER_", "") for x in xs)
    counts = {POSSIBLE: 0, IMPOSSIBLE: 0, UNEVALUATED: 0}
    verdicts = {i: a.node_verdict(n) for i, n in NODES.items()}
    for v in verdicts.values():
        counts[v.status] += 1
    L = ["# Stratégies de l'Allemagne : ce qui est possible, impossible, non évalué", "",
         "Écrit par `python -m hoi.strategies` (module `hoi/strategies.py`) à partir des fichiers du jeu 1.20.1.0 et du monde de",
         "départ de `hoi.setup.new_world()`. **Aucune partie simulée** : des `check` de `hoi/script.py` sur l'état du 1er janvier 1936,",
         "avec la date fixée tour à tour à " + ", ".join(d.isoformat() for d in DATES) + ", et les prérequis du focus supposés faits.", "",
         "## 1. Règle de verdict", "",
         "- **impossible** : seulement une condition lue ET évaluée que rien ne change (`has_dlc`, `has_game_rule`), un prérequis",
         "  introuvable, une exclusivité `mutually_exclusive`, un focus absent des fichiers.",
         "- **possible** : prérequis atteignables et `available` évaluée vraie à une des dates, état de départ et prérequis supposés faits.",
         "- **non évalué** : une condition est fausse au départ mais peut changer (effectifs, contrôle d'un État, guerre, gouvernement,",
         "  choix d'une IA, événement). Les conditions en cause sont citées. **Aucun rejet** n'est fondé sur elles.", "",
         f"Catalogue : {len(NODES)} nœuds (dont {sum(n.kind == 'guerre' for n in NODES.values())} guerres, "
         f"{sum(n.kind == 'allie' for n in NODES.values())} alliés), {len(SKELETONS)} squelettes. "
         f"Verdicts des nœuds : {counts[POSSIBLE]} possibles, {counts[IMPOSSIBLE]} impossibles, {counts[UNEVALUATED]} non évalués.", "",
         "## 2. Nœuds : focus, décisions, événements", "",
         "| Nœud | Genre | Focus (préfixe GER_ omis) | Décisions | Événements | Verdict | Cause |", "|---|---|---|---|---|---|---|"]
    for i, n in NODES.items():
        if n.kind == "guerre":
            continue
        v = verdicts[i]
        L.append(f"| `{i}` {n.label} | {n.kind} | {_cell(', '.join(n.focuses), 220)} | {_cell(', '.join(n.decisions))} | "
                 f"{_cell(', '.join(n.events))} | **{v.status}** | {_cell('; '.join(v.reasons) or ('available vrai le ' + v.date), 260)} |")
    L += ["", "## 3. Guerres et moyens d'entrer en guerre", "",
          "Moyens : *focus* (but de guerre créé par la récompense), *justification* (but `take_state`, `hoi.justify`), *événement*",
          "(réponse d'une IA), *appel* (faction), *garantie* (stratégie d'IA lue). Le verdict d'une guerre est celui de son meilleur moyen.", "",
          "| Guerre | Cible | Moyen | Via | Buts créés (lus dans la récompense) | Événements menant à un but | Verdict | Cause |",
          "|---|---|---|---|---|---|---|---|"]
    for i, n in NODES.items():
        if n.kind != "guerre":
            continue
        for k, m in enumerate(n.means):
            v = a.means_verdict(n, m)
            key = m.focuses[-1:]                      # le focus qui donne le moyen : le dernier de la chaîne
            goals = sorted({g for f in key for g in a.reads(f)["wargoals"]})
            evs = sorted({e for f in key for e in a.war_events(f)})
            L.append(f"| `{i}` {n.label if k == 0 else ''} | {n.target} | {m.kind} | {_cell(m.via, 170)} | {_cell(', '.join(goals), 110)} | "
                     f"{_cell(', '.join(evs or m.events), 100)} | {v.status} | {_cell('; '.join(v.reasons) or v.date, 230)} |")
    L += ["", "## 4. Conditions de guerre lues dans les focus allemands", "",
          "| Focus | Exige une guerre avec | Mène à la guerre avec (`will_lead_to_war_with`) | But de guerre à expiration nulle |", "|---|---|---|---|"]
    for f in sorted(a.tree):
        r = a.reads(f)
        if r["needs_war"] or r["leads_to"] or r["expire0"]:
            L.append(f"| `{f.replace('GER_', '')}` | {', '.join(r['needs_war']) or '-'} | {r['leads_to'] or '-'} | "
                     f"{'oui' if r['expire0'] else '-'} |")
    count, example = a.war_orders()
    L += ["", f"Ordre des guerres : parmi les 6 principales (Pologne, France, Danemark-Norvège, Royaume-Uni, URSS, Italie), "
          f"{count} ordres sur 720 respectent les prérequis lus (`needs`) quand les guerres passent par les focus ; "
          f"exemple : {' > '.join(example)}. Par justification (moyen sans prérequis de focus) les 720 ordres sont permis, au prix "
          "de 250 jours de justification (62 pour l'Italie, 875 pour la Suisse) et du pouvoir politique.", "",
          "## 5. Exclusivités mutuelles entre nœuds (calculées sur `mutually_exclusive` et les prérequis)", "",
          "| Focus qui s'excluent | Nœuds du premier focus | Nœuds du second focus |", "|---|---|---|"]
    L += [f"| `{x.replace('GER_', '')}` / `{y.replace('GER_', '')}` | {_cell(', '.join(sorted(l)), 200)} | {_cell(', '.join(sorted(r)), 200)} |"
          for (x, y), (l, r) in sorted(a.exclusion_groups().items())]
    kept, dropped = a.exploits()
    L += ["", "## 6. Exploits : comportement du jeu rattaché à une règle des fichiers", "",
          "| N° | Exploit | Règle citée et vérifiée | Vérifié |", "|---|---|---|---|"]
    L += [f"| {i} | {_cell(t, 170)} | {_cell(r, 330)} | {'oui' if ok else 'NON, écarté'} |" for i, t, r, ok in kept]
    L += ["", "Écartés (aucune règle retrouvée) :", ""]
    L += [f"- **{i}** {t} : {r}" for i, t, r in dropped]
    L += ["", "## 7. Squelettes : classement par intérêt et coût estimés (À VALIDER avec l'utilisateur)", "",
          "Intérêt : de 1 à 5, **mon estimation** (atteint-on les deux cibles, vite, avec une position tenable). Coût : années à simuler ×",
          "(1 + nombre de moyens qui dépendent d'une IA : événement, appel, garantie) ; unités arbitraires. Aucun squelette n'est rejeté ici",
          "sur une condition non évaluée.", "",
          "| Rang | Squelette | Description | Intérêt | Pourquoi | Coût | Focus compatibles | Verdict | Cause |", "|---|---|---|---|---|---|---|---|---|"]
    ranked = []
    for s in SKELETONS:
        v, _ = a.skeleton_verdict(s)
        how = dict(s.how)
        ai = sum(NODES[w].means[how.get(w, 0)].kind in ("evenement", "appel", "garantie") for w in s.wars)
        ranked.append((-s.interest, (s.horizon - 1936 + 1) * (1 + ai), s, v))
    for rank, (_, cost, s, v) in enumerate(sorted(ranked, key=lambda t: (t[0], t[1], t[2].id)), 1):
        compatible = "oui" if a.solve(a.skeleton_goals(s)) is not None else "NON"
        L.append(f"| {rank} | {s.id} | {_cell(s.label, 90)} | {s.interest} | {_cell(s.interest_why, 120)} | {cost} | {compatible} | **{v.status}** | "
                 f"{_cell('; '.join(v.reasons) or 'tous les nœuds possibles', 160)} |")
    L += ["", "Nœuds de chaque squelette :", ""]
    L += [f"- **{s.id}** : {', '.join(s.nodes)} ; guerres : {' > '.join(s.wars) or '-'}" for s in SKELETONS]
    L += ["", "## 8. Alliés : focus allemands et focus du partenaire", "",
          "Le partenaire est évalué avec lui comme racine, sur son seul `available` : ses prérequis et le choix de l'IA ne sont pas évalués.", "",
          "| Allié | Derniers focus allemands | Focus du partenaire | `available` du partenaire au départ |",
          "|---|---|---|---|"]
    for i, n in NODES.items():
        if n.kind == "allie":
            pv = a.partner_verdict(n)
            L.append(f"| `{i}` {n.target} | {_cell(short(n.ger[-3:]), 100)} | {_cell(', '.join(n.partner), 100)} | "
                     f"{_cell('; '.join(f'{f}: ' + ('available vrai' if v.status == POSSIBLE else 'available faux ou non évalué') for f, v in pv.items()), 230)} |")
    L += ["", "## 9. Limites", "",
          "- Le verdict `possible` vaut pour l'état de départ : il ne dit pas que le focus est utile ni que l'IA adverse suit.",
          "- Les justifications utilisent `hoi.justify` (durée = hypothèse du simulateur, voir `justify.ASSUMPTIONS`).",
          "- Les événements sont cités avec ce que leurs options font ; l'option choisie par une IA n'est pas jouée.",
          "- Les focus à progression dynamique (clé `dynamic`, par exemple form_organization_todt) ont un `available` qui évalue "
          "`custom_override_tooltip = { always = no }` : la documentation des déclencheurs dit que le contenu est évalué, mais le mécanisme "
          "réel de ces focus n'est pas lu ici ; ils restent *non évalués* et ne sont jamais rejetés.",
          f"- {len(SAFE_ERRORS)} blocs de conditions n'ont pas pu être lus par `hoi/script.py` (erreur du lecteur, traités comme non évalués), par exemple : "
          + "; ".join(sorted(set(SAFE_ERRORS))[:2]) + ".", ""]
    return "\n".join(L)


def main():
    text = render(Atlas())
    with open(os.path.join(HERE, "notes", "STRATEGIES.md"), "w", encoding="utf-8") as fh:
        fh.write(text)
    print(text[:2500])


if __name__ == "__main__":
    main()
