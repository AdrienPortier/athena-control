# Avis des quatre agents (16/12/2026)

Rapports recopiés tels quels, à relire avant tout changement d'approche. Les agents n'avaient pas accès au dépôt : aucun ne connaissait Athena.

---

## Physicien

**Method: experimental physics on a rewritable universe**

The script files give the constants and the binary hides the laws, so learn the laws and read the constants. Unlike a physicist, we can save the state as text, edit it and rerun. The loop writes and runs its own experiments; nobody measures rules by hand.

**Objects**
- **State:** the save, parsed into a typed graph (countries, regions, units, queues).
- **Prior grammar:** stock += flows; progress += rate until a threshold fires an effect; derived value = fold of base values and modifiers; random draw.
- **Laws:** small programs in that grammar.
- **Ledger:** every experiment, replayable.

**One loop**
1. Edit, load and immediately resave. Values that revert are probably derived caches; values that persist are candidate state.
2. Perturb inputs in many countries, advance, and diff. This yields a sparse causal graph. Weakly interacting countries act as parallel laboratories.
3. For each unexplained variable, an LLM proposes rival laws over its parents. A numeric optimiser fits any hidden constants.
4. Run the intervention where the rivals disagree most, including extremes that expose clamps and thresholds.
5. Accept a repair only if code length plus residuals shrinks, on the whole ledger and on held-out countries. A rule that fits only one country or date is rejected.
6. A residual with no visible cause signals hidden state or randomness. Add a latent variable or a distribution.

Keep the daily economy exact. Coarse-grain combat into rates, and refine only where the objective is sensitive.

**Not learned:** the AI's decision code (use the real game or a crude stochastic policy), the random-number stream, the UI, and anything irrelevant to the objective.

**Goal 2:** Translate the request into a score over save variables, confirmed by the user. Search action sequences in the replica, then replay the best ones in the real game across seeds. Differences return to the loop. "Optimal" means best found against the game's actual AI, not an equilibrium. Proofs or bounds hold only for the model.

**Patches:** replay the ledger and resynthesise only the broken laws.

**Why it should converge**

There is no general guarantee, since finite experiments cannot identify an arbitrary program. Convergence is plausible if laws are short, depend on few variables, and act on observable, editable state. Learning then splits into small problems with unlimited counterexamples. Expect near-exact economy, statistical combat and poor AI imitation.

**Rough cost (assumed, unmeasured)**

At 1–3 minutes per probe, one instance gives roughly 500–1,400 probes a day, each testing many countries. Expect hundreds to thousands of LLM calls. Whether several game instances can run at once is unknown.

**Most likely failure**

The save omits or ignores state that matters (front orders, supply, AI memory), or actions cannot be injected faithfully. The economy then converges but war does not, and the optimiser exploits exactly those errors.

**One cheap falsifier**

From one peacetime save, run 90 days twice unchanged, about eight times with the seed edited, and a few times with a deliberately different production plan.
- If unchanged runs differ, exact diffing is lost. Multiplayer out-of-sync reports mentioning seed and random count suggest determinism, but I have not confirmed it. The method becomes statistical and costlier.
- If seed-to-seed spread in factory output or stocks exceeds the gap between plans, the effective-theory premise fails.
- If seed edits or state edits are ignored on load, the intervention method fails.

**Legality**

No decompilation is needed. [SAS v World Programming, C-406/10](https://www.ippt.eu/sites/ippt/files/2012/IPPT20120502_ECJ_SAS_Institute_v_WPL.pdf) holds that an EU licensee may observe and test a program to find its underlying principles (seen in search summaries only). From memory, decompilation is allowed only narrowly, for interoperability. Check Paradox's EULA, and do not redistribute game files.

**Closest prior work**

Seen only as search summaries:
- [WorldCoder](https://arxiv.org/pdf/2402.12275v1) and [PoE-World](https://arxiv.org/abs/2505.10819): LLM-written programs as world models, the nearest match to the loop.
- [Das et al., POPL 2023](https://par.nsf.gov/biblio/10403561): synthesis of reactive programs with hidden state.
- [Churchill & Buro 2011](https://ojs.aaai.org/index.php/AIIDE/article/view/12435): build-order search in StarCraft.

Unverified, from memory: SINDy (Brunton et al.), AI Feynman (Udrescu and Tegmark), the Robot Scientist (King et al.) and Ljung's system identification. My few searches found nothing doing this end to end for a closed strategy game.

---

## Apprentissage automatique

**Method: counterexample-driven synthesis of a factored code model**

**Objects**
- **State:** typed tables induced automatically from save-file keys.
- **Constants:** parsed from the script files and read by name, never refitted.
- **Model:** many small programs, one per variable family. Each declares its parent variables and update frequency, which together form a dependency graph.
- **Evidence:** an append-only store of transitions (save, actions, later save), each reproducible by an experiment script.
- **Objective:** a scoring function that the LLM compiles from natural language.

**The single loop**
1. Compute the slice: the variables that causally feed the objective.
2. Plan in the model (beam search or MCTS over focus, research, construction and production choices). Keep a committee of surviving programs and favour optimistic plans.
3. Choose an experiment automatically: the best plan, or a mod-built setup where the committee disagrees most.
4. Run it in the game, save at checkpoints and compare with predictions.
5. Find the earliest wrong variable. Judge each program with the true parent values as input, so errors do not contaminate one another.
6. The LLM rewrites that one program. Accept it only if it improves fresh data without breaking stored transitions, preferring the shorter program.

The learner contains no hand-written HOI4 rules. After a patch, re-parse the files, rerun the experiments and repair only what fails.

**Deliberately not learned:** anything already in the scripts, exact random draws, rendering, and the AI's internal logic. Combat and AI opponents become calibrated statistical models. This is the physicist's approach: controlled perturbations, exact laws where possible and statistical laws elsewhere.

**Why it should converge**
- One huge search becomes many small ones.
- If a rule is expressible and its inputs are saved, each counterexample eliminates wrong candidates.
- If the planner exploits a model error, running the plan exposes it.
- The loop stops when predicted and real scores of the best plans agree.

This does not guarantee global optimality: unexplored regions can stay wrong. "Provable" optimality holds only inside the model, for example by exact search on deterministic economic parts.

**Rough cost (guesses)**
- 50 to 200 variable families, about 1,000 to 4,000 LLM calls.
- Several hundred runs of 2 to 5 minutes, roughly 1 to 2 days on one instance.
- About a day more for full-campaign validation.
- Whether several instances can run in parallel is unchecked.

**Most likely failure**
The economy works, war does not. A military objective's slice pulls in combat, supply and AI behaviour, with possible hidden state and errors that compound over years. A second gap is execution: applying a plan unattended needs interface automation or AI-steering scripts, which may not reproduce it faithfully.

**Cheap falsification experiment**
1. Load one save twice and run 30 days each time. Also compare an uninterrupted run with a save-and-reload run. This reveals randomness or unsaved state. If runs diverge, exact matching must give way to distributions.
2. Give the generic loop about 50 transitions from a few countries, economy only, with 500 LLM calls. Test on an unseen country and period.

Proposed failure thresholds: under 90% of changed variables predicted exactly one step ahead, or over 5% stockpile error at 90 days.

**Legality:** no decompilation is needed. EU Directive 2009/24 lets a licensed user observe, study and test a program, but allows decompilation only narrowly, for interoperability. The game's licence very likely forbids it (not checked).

**Closest prior work** (found by search, not read in full)
- [WorldCoder](https://proceedings.neurips.cc/paper_files/paper/2024/file/820c61a0cd419163ccbd2c33b268816e-Paper-Conference.pdf): LLM repairs a code world model when predictions fail.
- [GIF-MCTS](https://arxiv.org/abs/2405.15383): tree search over code world models.
- [Code World Models for General Game Playing](https://arxiv.org/abs/2510.04542v1): synthesised game models used for planning.
- [PoE-World](https://arxiv.org/html/2505.10819v4) and [OneLife](https://arxiv.org/html/2510.12088): many small programmatic rules, the closest to this factoring.
- [Causal induction from gameplay traces](https://arxiv.org/html/2602.00190).

**Unverified:** PatchWorld (counterexample-guided repair), seen only as cited in [another paper's summary](https://arxiv.org/html/2607.25236). CEGIS (Solar-Lezama), CEGAR (Clarke et al.) and value equivalence (Grimm et al.) are from memory.

A quick search found no research on simulating or optimising HOI4.

---

## Analyse de programmes

**Idea.** Don't write one formula per game feature. Learn one small composition grammar that all the hidden logic must be written in, and let an automatic loop fill it in by trial and error against the game.

**Objects**
- **State** `S`: the parsed save, with its schema discovered automatically.
- **Compiled, not learned:** a parser and interpreter for the script files (triggers, effects, modifiers, constants). It is regenerated after each patch. Its operators' meanings, where unknown, are also tested.
- **Learned:** only the binary's combinators, such as how modifiers stack, clamps, ramps, update order and rounding. There is one shared grammar (sum, product, min/max, piecewise linear, aggregation over collections, daily/weekly scheduling).
- **Corpus:** every experiment as (initial save, actions, resulting save).

**Single loop** (counterexample-guided synthesis)
1. Keep several candidate programs that fit the corpus.
2. Choose automatically a scenario on which they **disagree**. This is the physicist's discriminating experiment.
3. Run the game and the replica from the same state, then diff.
4. Shrink the failure: find the first divergent date and the most upstream wrong variable, then perturb inputs to see which ones affect it.
5. An LLM repairs only the combinator that owns that variable. Accept it only if the whole corpus still passes.
6. Plan strategies on the replica, replay the best ones in the real game, and feed divergences back as counterexamples.

After a patch, replay the corpus. Failing tests locate the changed rules. The corpus of experiments is the durable asset.

**Strategy (goal 2).** The LLM turns the sentence into a metric, horizon and constraints over `S`, shown to the player for confirmation. Tree search or evolutionary search produces ordered menu actions. Claim "best found, checked in the real game", not "optimal". Proofs are realistic only for isolated subproblems such as construction or research order, and only relative to the model.

**Deliberately not learned**
- The exact random number stream; random outcomes become distributions.
- Exact AI opponent behaviour; fit a stochastic environment from observed games and seek robust strategies.
- Front-line micromanagement and bit-exactness on random quantities.

**Why it should converge.** The replica is reset to the game's state before each comparison, so errors don't compound and rules can be learned separately. With a finite grammar and repeatable answers, each counterexample eliminates candidates. This guarantees agreement only on tested behaviour. A rule outside the grammar shows up as a persistent failure, which signals that the grammar must be widened.

**Rough cost (guesses, unmeasured).** At 1–3 minutes per scenario on one game instance, you get about 500–1,400 experiments a day. About 100 rule families at 10–30 repairs each means 1,000–3,000 LLM calls. Economy, research and production might take weeks. Combat, supply and AI may never reach high fidelity.

**Most likely failure.** The save omits state the game uses (caches, AI plans, combat or pathfinding internals), or recomputes values on load. The loop then chases noise. War objectives are the most exposed.

**Cheap falsifier (about a day)**
1. Load one save twice with no input, run 30 days and diff.
2. Compare an uninterrupted run with save, reload, continue.
3. Check that an edited save loads and behaves consistently.

Large divergences in non-random fields kill the method as stated. If it passes, ask the loop to recover construction progress alone and predict held-out scenarios exactly.

**Legality.** No decompilation is used. Automated experiments should still be checked against the Paradox licence, which I did not read.

**Closest prior work**
- [PoE-World](https://arxiv.org/abs/2505.10819): world model as many small LLM-written programs (abstract read).
- [When a Verified World Model Still Loses](https://arxiv.org/pdf/2607.14169): high transition accuracy can still give losing play, hence step 6 (abstract read).
- [WorldCoder](https://arxiv.org/pdf/2402.12275v1), [Code World Models for General Game Playing](https://arxiv.org/abs/2510.04542v1) and [PatchWorld](https://huggingface.co/papers/2605.30880.md): code learned from trajectories, the last with counterexample-guided repair (search summaries only).
- CEGIS (Solar-Lezama), L* (Angluin), delta debugging (Zeller) and Daikon: from memory, not verified.

The [HOI4 wiki](https://hoi4.paradoxwikis.com/Launch_options) reportedly lists `-start_save` and `-auto_run`, which would help unattended runs. I only saw this in a search summary because the page did not load.

---

## Sceptique, proposition

**Recommendation: do not replicate HOI4. Use the game as the simulator, and keep models only as disposable filters.** A model needs to be accurate enough to rank the decisions you care about, not to reproduce the state.

**Method: searching player programs against the real game**
1. **Objective.** An LLM turns the natural-language goal into a score computed from save variables. The user confirms it.
2. **Policy.** A short program: focus order, research priorities, construction and production mix, templates, front posture, with conditions ("if war by date X").
3. **Actuator.** A generator compiles the policy into a mod, and an AI executor plays your country against the normal AI opponents.
4. **Search.** Seed with community builds and LLM proposals, then mutate. Spend few runs on weak candidates and repeated runs on finalists.
5. **Checkpoints.** Keep a diverse archive of saves and search campaign segments from them.
6. **Optional filter.** An LLM-written economy model, repaired whenever it mis-ranks two policies that the game has scored.
7. **Output.** Remove steps from the winner one at a time and keep those that change the score. This gives the ordered list.

After a patch, the program regenerates the mod, reruns compliance tests (did the game do what was ordered?), and searches again. No decompiling is needed.

**What scripts can force**
- **Focuses:** strongly, through AI plans or weights. `complete_national_focus` grants one instantly.
- **Research, construction, production:** AI weights are mostly soft. `add_equipment_production` creates a line, but the AI may reallocate it.
- **Templates:** can be scripted, but the AI may change or ignore them.
- **Front orders:** I know of no effect that draws a player's battle plan; only AI weights (unverified).
- **Cheats:** effects that grant technology, buildings or units skip time and cost. Use them to set up tests, never inside a policy.

Editing the text save before loading may be a stronger actuator (untested). `-start_save` and `-start_speed` launch options are reported. The game's wiki would not load, so check all of this.

**What it gives up**
- A faithful replica (part of goal 1).
- Proof of optimality. You get "best tested, with error bars". Proofs are possible only inside the economy model.
- Fine combat micromanagement.

**Rough cost**
Assuming one game at a time and 30–90 minutes per evaluation, that is about 15–50 runs a day, or a few hundred in two weeks. That can improve 10–30 choices, not hundreds. Shorter segments help.

**Most likely failure**
The executor gap. The AI overrides or distorts the policy, so score differences reflect AI behaviour, and the advice does not transfer to a human. GUI automation or a human replay of the finalists is the check, and it is slow.

**Cheap falsifying experiment (about one day)**
Force two very different openings (civilian factories first, military factories first) and run each 10 times to January 1939.
- **Compliance:** reject the actuator if under about 90% of ordered choices appear in the saves.
- **Signal:** reject direct search if seed noise hides this large difference.

First, load one save twice and compare. If runs are reproducible, paired seeds reduce noise. Changed policies may still consume random numbers differently.

**Closest prior work**
- [Build order optimization in StarCraft](https://ojs.aaai.org/index.php/AIIDE/article/view/12435) (Churchill and Buro): search over an economy model. Seen in search results.
- [WorldCoder](https://arxiv.org/pdf/2402.12275v1): LLM-written world models. Seen in search results.
- [Value equivalence](https://arxiv.org/abs/2011.03506v1): models judged by usefulness for decisions. Seen in search results.
- [noahsabaj/HOI4-AI](https://github.com/noahsabaj/HOI4-AI): a pixel-and-mouse HOI4 agent. I read its page, which says there is no trained combat agent yet. It also [launches from saves](https://github.com/noahsabaj/HOI4-AI/pull/52), not yet tested live.
- Go-Explore (Ecoffet et al.), for the checkpoint archive: **not verified**.
- I found no published work doing this exact loop on HOI4; the search was brief.

---

## Sceptique, critique du plan

**1. Le critère de réussite ne prouve pas qu'on copie le jeu.** Une comparaison à un pas, depuis le vrai état, masque la dérive. « 90 % des variables » peut être atteint avec des compteurs faciles, les 10 % faux étant ceux qui décident de la stratégie. Si une valeur intermédiaire ou l'ordre de calcul n'est pas dans la sauvegarde, réparer « une seule règle » peut ne jamais aboutir. Après une mise à jour, rejouer les anciennes expériences ne détecte pas les mécaniques nouvelles.

**Correction.** Exiger un seuil par famille, avec tolérance définie. Ajouter l'erreur en boucle libre et surtout la capacité à classer deux stratégies comme le jeu. Relancer la découverte après chaque mise à jour.

**2. La stratégie, votre second but, arrive en dernier et reste floue.** Rien ne définit le langage des stratégies, l'algorithme de recherche, le nombre de graines ou qui exécute les choix. Avec 10 % d'ordres ignorés et des batailles menées par l'IA, un objectif militaire n'est pas vérifiable, et la liste peut ne pas valoir pour un joueur humain.

**Correction.** Lancer la recherche directe dès l'étape 0, en parallèle. Mesurer le bruit, contrôler l'obéissance par type d'action, limiter d'abord les promesses aux objectifs économiques, et faire rejouer la meilleure liste par un humain.

**3. L'étape 1 ne peut presque rien réfuter.** Forge est écrit par nous, sans doute entièrement observable et exprimable dans la grammaire visée. Réussir n'apprend rien sur HOI4. Le vrai risque n'est testé qu'à l'étape 2, avec une durée de « 1 à 2 jours » sans base mesurée.

**Correction.** Juste après l'étape 0, un pilote dans le vrai jeu sur une seule famille (par exemple le stock d'équipement), avec arrêt chiffré : exactitude sur situations neuves, nombre d'appels au modèle, temps par sauvegarde. Forge devient un simple test unitaire.
