Optimizing in a simulator is easy. Knowing how much you lose by doing so is the hard part.

I have been working on a simple version of that question: a strategy game that is closed source and takes an hour per game, and a fast copy of it rebuilt from its script files. Search happens in the copy; a few policies are played in the real game and used to correct the copy.

The result I find most useful: only the ranking of policies matters. The loss of the policy chosen in the simulator is at most twice the discrepancy "up to any increasing change of scale", a quantity that is never larger than the usual bound and that is zero for a simulator wrong by a constant. It has a closed form (half the largest ranking inversion) and can be estimated from the audits.

Tested on a copy of the engine with secret constants, the corrected simulator predicts unplayed policies 3 to 6 times better. Honest limits: the certificate is correct but too loose at the budgets used, and the real game has not been audited yet.

Code and paper: github.com/AdrienPortier/athena-control

Feedback welcome, especially from people working on simulation-based optimization or multi-fidelity methods.

#simulation #optimization #decisionmaking #wargaming
