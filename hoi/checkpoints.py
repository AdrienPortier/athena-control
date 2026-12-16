"""State-checkpoint tree for period-based branching, strategy deviations, and multi-agent play.

Allows saving and restoring the exact Athena Engine state (World + Theatre + Policies)
at milestone dates (e.g. 1937-01, 1938-09, 1939-08, 1940-06, 1941-01) so that:
  - evaluating a late-war deviation never re-simulates earlier years,
  - multiple countries can swap policies at any branch node (multiplayer / multi-agent ready),
  - full deterministic reproducibility is preserved (including w.rng state).
"""
import copy
import datetime as dt
import os
import pickle


DEFAULT_MILESTONES = (
    "1937-01-01",
    "1938-09-01",
    "1939-08-01",
    "1940-06-01",
    "1941-01-01",
)


def save_checkpoint(engine, path):
    """Persist the full Engine state (World, Theatre, RNG, policies) to a pickle file."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path + ".tmp", "wb") as f:
        pickle.dump(engine, f, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(path + ".tmp", path)
    return path


def load_checkpoint(path, policies_override=None):
    """Load a saved Engine and optionally swap one or more country policies (multi-agent ready).

    `policies_override`: optional dict `{tag: strategy_dict_or_policy}` applied cleanly on top
    of the loaded Engine (e.g. `{"GER": strat_ger}` or `{"GER": strat_ger, "SOV": strat_sov}`).
    """
    with open(path, "rb") as f:
        engine = pickle.load(f)
    if policies_override:
        from .player import Player
        for tag, spec in policies_override.items():
            if isinstance(spec, dict):
                engine.policies[tag] = Player(engine.ai, spec, tag)
            else:
                engine.policies[tag] = spec
            if hasattr(engine.policies[tag], "apply_intel"):
                engine.policies[tag].apply_intel(engine.w, tag)
    return engine


def clone_engine(engine, policies_override=None):
    """Fast in-memory branch of an Engine state (avoids disk I/O for tree search / MCTS)."""
    cloned = copy.deepcopy(engine)
    if policies_override:
        from .player import Player
        for tag, spec in policies_override.items():
            if isinstance(spec, dict):
                cloned.policies[tag] = Player(cloned.ai, spec, tag)
            else:
                cloned.policies[tag] = spec
            if hasattr(cloned.policies[tag], "apply_intel"):
                cloned.policies[tag].apply_intel(cloned.w, tag)
    return cloned


class CheckpointTree:
    """Lightweight tree of named Engine checkpoints keyed by (branch_id, milestone_date)."""

    def __init__(self, root_dir):
        self.root_dir = root_dir
        os.makedirs(root_dir, exist_ok=True)

    def path_for(self, branch_id, date_iso):
        safe = f"{branch_id}_{date_iso}".replace("/", "_").replace(":", "_")
        return os.path.join(self.root_dir, f"{safe}.ckpt.pickle")

    def has(self, branch_id, date_iso):
        return os.path.exists(self.path_for(branch_id, date_iso))

    def record_spine(self, engine, branch_id="root", milestones=DEFAULT_MILESTONES):
        """Advance `engine` across `milestones` and save a checkpoint at each milestone date."""
        saved = {}
        for m in sorted(milestones):
            target = dt.date.fromisoformat(m)
            if engine.w.date < target:
                engine.run_until(target)
            saved[m] = save_checkpoint(engine, self.path_for(branch_id, m))
        return saved

    def branch_from(self, branch_id, date_iso, policies_override=None):
        """Load a saved node and apply new policy(ies) for any subset of countries."""
        return load_checkpoint(self.path_for(branch_id, date_iso), policies_override=policies_override)
