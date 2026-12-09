# -*- coding: utf-8 -*-
# Contenu de paper_v2.tex : exécuté par build_v2.py (B, NL, blk, span, add, OLD sont définis).

# ============================== R1 : résumé et introduction ==============================
add(r"""\maketitle

\begin{abstract}
A policy for a closed-source stochastic game is searched in a fast simulator that is corrected by a few audits, that is, a few games played in the real game. We ask how much value the returned policy loses with respect to the best policy of the game, and how this loss can be certified. We show that the loss is at most twice the \emph{rank discrepancy} between simulator and game, a quantity that is unchanged by any increasing change of scale of the simulator and is never larger than the value discrepancy of the usual simulation lemma. We give its closed form, its estimation from noisy audits, a calibration criterion adapted to it, search methods that propose candidates without biasing the reported value, and a two-loop procedure with stopping tests and a convergence theorem. The method is tested on a copy of the engine with secret constants and on a closed-form black box, where the truth is known: it predicts unplayed policies three to six times better than the uncalibrated simulator, and the certificate it computes is correct but vacuous at the budgets used. The application is \emph{Hearts of Iron IV}. Every statement is marked as proved, cited or assumed.
\end{abstract}

\setcounter{tocdepth}{1}
{\small\tableofcontents}
\vspace{0.6em}
""")

add(r"""\section{Introduction}\label{sec:intro}
\emph{The problem.} The game $f_{\mathrm H}$ (\emph{Hearts of Iron IV}) is a program whose source is unavailable; one complete campaign takes about $60$~minutes, and the only programmatic interface is a log of state variables written by a script hook. A \emph{policy} is a complete strategy for a player (focuses, decisions, production, army, conquests). We want a policy of high value for a given objective, for example the score of Germany at a given date, but policies cannot be optimized directly in the game. We therefore build from the game's script files a fast simulator $f_{\mathrm A}(\cdot;\psi)$, called \emph{Athena}, with adjustable engine constants $\psi$, optimize in it, and bring the result back. The question is: \emph{how much value does the transferred policy lose with respect to the best policy of the game, and can this loss be certified?}

\emph{The approach.} Two loops alternate. In the first, candidate policies are searched in Athena. In the second, a few of them are \emph{audited}, that is played in the game, and the gap between Athena and the game is used to correct $\psi$. This is the structure of space mapping and of trust-region model management (Section~\ref{sec:related}); what we study is the guarantee it gives and how it can be computed.

\emph{Main results.}
\begin{enumerate}
\item[\textbf{A.}] \emph{Rank-invariant transfer} (Theorem~\ref{thm:rank}). The loss of the policy optimal in Athena is at most $2\delta_{\mathrm{rank}}$, where $\delta_{\mathrm{rank}}$ is the discrepancy between game and simulator up to any increasing change of scale of the simulator. It has a closed form (half the largest inversion between the two rankings), is at most the value discrepancy $\delta$ of the classical bound $2\delta$, and can be much smaller: a simulator that is wrong by a constant loses nothing.
\item[\textbf{B.}] \emph{Certificate from noisy audits} (Proposition~\ref{prop:cert}, Corollary~\ref{cor:finite}). With $n$ games per audited policy, the loss is bounded, with probability $1-\delta$, by a quantity computed from the audits, of the form $2\hat\delta+4t+{}$(a covering term), with $t=\sqrt{\ln(2N/\delta)/(2n)}$. Its price is explicit: it is informative only for $n$ of the order of $10^2$ games per audit.
\item[\textbf{C.}] \emph{Convergence and its limits} (Theorem~\ref{thm:conv}, Propositions~\ref{prop:fit}--\ref{prop:rate}). Under realizability up to $\nu$, Lipschitz regularity, audit coverage and audit accuracy, the loss falls to $2\nu$ plus the terms of B. The covering term cannot be made small in the metric of the decision schema, which is mostly categorical, so the guarantee is in practice local to the audited policies; the rate in the number of audits is not observable.
\item[\textbf{D.}] \emph{Method} (Sections~\ref{sec:fit}--\ref{sec:loop}). A calibration criterion (worst case, penalized, by rank), two search methods that propose candidates without biasing the reported value (a multi-fidelity funnel and a rollout-scored tree with random cut dates), a rule by which both parameter sets grow, and a treatment of opposing players by a covering error (Section~\ref{sec:adv}).
\end{enumerate}
Section~\ref{sec:experiments} tests these statements against known truths: a copy of Athena with secret constants (the \emph{synthetic control game}) and a closed-form black box. The method predicts unplayed policies three to six times better than the uncalibrated simulator; the certificate is correct and vacuous at the budgets used.

""" + OLD[OLD.index(B + "paragraph{Related work and what is new.}"):OLD.index("% ======================================================================================" + NL + B + "part{The problem and its objects}")].replace(
    B + "paragraph{Related work and what is new.}", B + "subsection*{Related work and contributions}" + B + "label{sec:related}", 1) + r"""
\emph{Plan.} Section~\ref{sec:setting} fixes the objects and notation. Section~\ref{sec:transfer} states the transfer results A and B with their statistics. Section~\ref{sec:fit} says what is adjusted and how. Section~\ref{sec:search} gives the search methods. Section~\ref{sec:loop} gives the two-loop procedure, the stopping tests and the convergence theorem (C). Section~\ref{sec:adv} treats opposing players. Section~\ref{sec:experiments} reports the experiments and Section~\ref{sec:discussion} the limits and directions. The appendices hold what the argument uses but does not depend on: statistics, the score of Germany, validation levels, implementation, earlier campaigns and the figures.
""")

# ============================== R2 : sections 1 et 2 ==============================
add(r"""\section{Setting and notation}\label{sec:setting}
""" + blk("def:omega") + blk("def:value") + blk("def:registry") + blk("def:psi") + r"""
Athena implements the mechanics of the game from its script files (industry, construction, laws, focus trees, research, production, divisions, land combat, supply, air and naval war, diplomacy, peace conferences, the rules of the other countries). These mechanics are not parameters of the calibration: $\psi$ contains only the constants that the data files do not determine, or that the game computes in a way not reproduced exactly. $|J|=6$ is a starting point; the policy $\theta$ is a separate object of much larger dimension, described in Section~\ref{sec:fit}.

""" + blk("def:good") + r"""
\paragraph{Fixed objective.} The score $Z_\omega$ is evaluated at the end of the game, at the deadline, and never replaced by an intermediate indicator when policies are ranked: an intermediate reward added to a final objective changes the optimum in general, and potential-based shaping is the only additive form that preserves it \citep{ng1999}. For Germany, $Z_\omega$ is a composite of victory, capitulation avoided, territory, industry and army, in $[0,1]$, defined in Appendix~\ref{app:zger}.

\paragraph{Observation.} The game is a partially observable stochastic process \citep{kaelbling1998}: the player observes a filtered snapshot $o_t$ of the state $s_t$ and chooses $u_t=\pi_\theta(o_t)$, the policy $\theta$ fixing $\pi_\theta$.

\paragraph{Running test case.} The \emph{synthetic control game} is a second copy of Athena, the \emph{hidden engine}, in which a few engine constants are secretly set to values other than nominal. The method is run against it as against the real game: it sees only the scores of the games it chooses to play. Since the secret values are known, one can check afterwards whether the method found them and whether the policy it returns is good. It is the only setting in which the guarantees below can be compared with the truth (Section~\ref{sec:planted}).

\begin{center}\small
\begin{tabular}{@{}ll@{}}
\toprule
Symbol & Meaning\tabularnewline
\midrule
$f_{\mathrm H}$, $f_{\mathrm A}(\cdot;\psi)$ & the game; Athena with engine scales $\psi$\tabularnewline
$\theta\in\Pi$, $\xi$ & policy; seed (all randomness of one game)\tabularnewline
$Z\in[0,1]$, $J(\theta)$ & score of one game; value (mean score, with a weight $\eta$ on the worst quarter)\tabularnewline
$\JH$, $\JA$ & value in the game; value in Athena\tabularnewline
$\delta$, $\delta_{\mathrm{rank}}$ & value discrepancy; rank discrepancy (Section~\ref{sec:transfer})\tabularnewline
$t$, $n$, $\delta$ in probabilities & accuracy of an estimate; games per policy; failure probability\tabularnewline
$\mathcal C$, $\mathcal A\subset\mathcal C$ & candidate policies; audited candidates (played in the game)\tabularnewline
\bottomrule
\end{tabular}
\end{center}

\section{From the simulator to the game}\label{sec:transfer}
We first fix the statistics of noisy scores, then bound the loss incurred by optimizing in Athena what should be optimized in the game.

\subsection*{Estimating values}
Throughout, $X_1,\dots,X_n\in[0,1]$ are the scores of $n$ independent games of one policy and $\hat J=\frac1n\sum_iX_i$ estimates the mean part of $J$; the tail part ($\eta>0$) is estimated on held-out seeds and reported with its sample size, since a concentration bound for the empirical $\CVaR$ is not proved here.

""" + blk("lem:hoeffding", comment=False) + blk("prop:union", comment=False) + r"""
Hence $n=\lceil\ln(2K/\delta)/(2t^2)\rceil$ games per policy give accuracy $t$ on $K$ policies at level $1-\delta$: halving $t$ multiplies $n$ by four, while multiplying $K$ by ten adds only $\ln 10/(2t^2)$ games. At $\delta=0.05$, $K=10$, $t=0.12$ this is $209$ games per policy; one game costs about $35$ minutes on the real engine for a full campaign and about $100$~s on the 1936-1937 window (Section~\ref{sec:status}), so certified statements are made on short windows or on few policies.

""" + blk("prop:select", comment=False) + blk("prop:curse") + r"""
\subsection*{The simulation inequality}
Let $\mathcal C$ be the finite set of candidates produced by a search in Athena, $\hat\theta$ the one Athena prefers, and $\Delta=\JH-\JA$ the error of Athena on a candidate.

""" + blk("def:delta", comment=False) + blk("ass:delta") + blk("thm:sim", comment=False) + r"""
\emph{Known} \citep{kearns2002,asadi2018,luo2019}. The hypothesis is on every candidate, but $\delta$ can only be measured on audited ones, so what follows is first stated for $\mathcal C$ and later (Section~\ref{sec:loop}) extended by coverage.

""" + blk("def:rankdisc", comment=False) + r"""
$\delta_{\mathrm{rank}}$ measures how far Athena is from the game \emph{up to any increasing change of scale}: an offset, a factor or any monotone distortion of its scores costs nothing. Taking $g(x)=x$ shows $\delta_{\mathrm{rank}}\le\delta$.

""" + blk("prop:rankform", comment=False) + blk("thm:rank", comment=False) + r"""
\emph{Ours.} This is Theorem~\ref{thm:sim} with $\delta$ replaced by $\delta_{\mathrm{rank}}\le\delta$. Two consequences. Calibration should minimize the rank discrepancy and not the value discrepancy: a model wrong by a constant but ranking correctly loses nothing (Section~\ref{sec:fit}). And $\delta_{\mathrm{rank}}$ is computable in closed form from audits, which gives a certificate.

""" + blk("ex:rank", comment=False) + r"""
\subsection*{Certificate from noisy audits}
Audits give $\JH$ only through estimates, and $\JA$ is computed on enough seeds to be treated as exact for ranking purposes (its noise is handled by Theorem~\ref{thm:both} below).

\begin{proposition}[Certificate on a finite set]\label{prop:certfinite}
Let $\hat J_{\mathrm H}(\theta)$ be estimated on $n$ games for each $\theta\in\mathcal C$, with $|\hat J_{\mathrm H}-\JH|<t$ on $\mathcal C$ (probability at least $1-\delta$ if $n\ge\ln(2|\mathcal C|/\delta)/(2t^2)$, Proposition~\ref{prop:union}), and let $\hat\delta_{\mathrm{rank}}$ be the closed form of Proposition~\ref{prop:rankform} computed on the estimates. Then $|\hat\delta_{\mathrm{rank}}-\delta_{\mathrm{rank}}|\le t$, and the policy $\hat\theta$ preferred by Athena satisfies
\[
\JH(\hat\theta)\ \ge\ \max_{\mathcal C}\JH-2\bigl(\hat\delta_{\mathrm{rank}}+t\bigr).
\]
\end{proposition}
\begin{proof}
An inversion $\JH(a)-\JH(b)$ with $\JA(a)\le\JA(b)$ moves by at most $2t$ when $\JH$ is replaced by its estimates, so half the largest inversion moves by at most $t$. Theorem~\ref{thm:rank} then gives the bound with $\delta_{\mathrm{rank}}\le\hat\delta_{\mathrm{rank}}+t$.
\end{proof}
\emph{Ours.} The certificate costs $n$ games for each of the $|\mathcal C|$ policies it covers; on a subset $\mathcal A\subset\mathcal C$ it covers only $\mathcal A$, and the passage from $\mathcal A$ to $\mathcal C$ is the covering term of Section~\ref{sec:loop}. When $\JA$ is also estimated with accuracy $t$:

""" + blk("thm:both", comment=False) + r"""
The calibration of $\psi$ is a separate matter (Section~\ref{sec:fit}); here $\psi$ is any fixed value.
""")

# ============================== R3 : sections 3 et 4 ==============================
add(r"""\section{Adjusting the simulator}\label{sec:fit}
Two families of parameters are adjusted, of different nature: the engine constants $\psi$, which correct Athena where the data files leave a constant undetermined, and the strategy parameters $\theta$, which describe the policy. Both are generated from the game data and extended by a stated rule.

\subsection*{Strategy parameters}
""" + blk("def:schema", comment=True) + blk("def:unfreeze", comment=False) + blk("prop:unfreeze", comment=True) + r"""
\subsection*{Engine constants: criteria}
An \emph{audit} is a policy $a$ played in the game; $\hat J_{\mathrm H}(a)$ is the mean score of its $n$ games, $\mathcal A_k$ the set of audits up to iteration $k$, and $r_a(\psi)=\hat J_{\mathrm H}(a)-\JA(a;\psi)$ its residual: what the game gave minus what Athena predicts. $\sigma_{\mathrm H}$ and $\sigma_{\mathrm A}$ are the standard deviations of one score across repetitions of the same policy, in the game and in Athena; they are the smallest discrepancy that can be attributed to a defect and not to chance. Three criteria are used for $\hat\psi_{k+1}$.
\begin{itemize}
\item \emph{Worst case} (the one of Theorem~\ref{thm:conv}): $\min_{\psi\in\Psi_J}\max_{a\in\mathcal A_k}|r_a(\psi)|$, which controls the discrepancy $\delta_k$ of the guarantee.
\item \emph{Penalized}: $\min_{\psi}\sum_a r_a(\psi)^2/s^2+\|\psi-\mathbf1\|^2/\sigma_\pi^2$, a ridge centred on the nominal engine \citep{hoerl1970}, maximum a posteriori under a Gaussian prior of standard deviation $\sigma_\pi$ on each scale, with $\lambda=s^2/\sigma_\pi^2$ and $s$ the noise of one score \emph{measured on the engine} (Definition~\ref{def:pen}). It has a unique minimizer even when the constants are not separately identifiable (Propositions~\ref{prop:ident}, \ref{prop:pen}).
\item \emph{By rank} (\emph{ours}, specified): $\min_\psi\delta_{\mathrm{rank}}(\mathcal A_k;\psi)$, the criterion that Theorem~\ref{thm:rank} actually uses. It is piecewise linear in the simulated values and costs the same simulations as the others; it has not been exercised on the engine.
\end{itemize}
""" + blk("def:pen", comment=False) + blk("prop:pen", comment=False) + r"""
\subsection*{Engine constants: computation}
$\JA$ is a simulation, not a formula, so each step solves the criterion on a local affine model fitted on a few simulations and verified by true ones.

""" + blk("proc:psiupdate", comment=True) + r"""
\subsection*{Growth of both spaces}
Fixing $J$ and $\mathcal S$ in advance would either limit the engine to what was foreseen or let the optimizer exploit what the engine does not model. Both spaces grow when, and only when, a stated test shows that the current one is the limit. The ingredients are known: nested models that grow with the evidence \citep{chen2007}, progressive widening of the actions of a tree search \citep{chaslot2008}, and allocation of a budget across spaces of different sizes by successive elimination \citep{li2018,jamieson2016}.

""" + blk("def:noise", comment=False) + blk("def:stagn", comment=True) + blk("prop:nest", comment=True) + blk("proc:expand", comment=False) + blk("def:admissible", comment=True) + blk("proc:growth", comment=False) + blk("thm:growth", comment=True) + r"""
Repair of the code comes before engine parameters, the engine before the strategy, and innovation last; a policy found in a larger space is trusted only through an audit. Appendix~\ref{app:examples} gives a worked example of an engine expansion on a black box with a registry.

\section{Searching policies in Athena}\label{sec:search}
Every search method has the same job: produce candidate policies from Athena at limited simulation cost. None is trusted for the value it reports. The value of a returned policy is always re-estimated on seeds that played no role in the selection, and the guarantees concern that re-estimated value: a search can lose the optimum, but it cannot bias the reported value.

\subsection*{Multi-fidelity funnel}
""" + blk("def:funnel", comment=False) + blk("prop:funnel", comment=True) + r"""
\subsection*{Rollout-scored checkpoint tree}
When the decisions of a campaign are sequential, a tree that saves the state of the simulator at checkpoints and branches from it avoids replaying the common prefix. A beam ranked on an intermediate indicator at its checkpoint can discard the optimum, as was observed in earlier experiments; the remedy is to score each node by what it leads to at the deadline.

""" + blk("def:rtree", comment=False) + blk("prop:rtree", comment=False) + r"""
Item (iv) is why the retained path is replayed from $t_0$ on fresh seeds: selecting on $\hat V$ alone would bias the reported value (Proposition~\ref{prop:curse}).

\paragraph{Random cut dates (ours).} The date at which a policy changes is itself a parameter, and fixed checkpoints impose an arbitrary grid that may fall just before an event that matters (a declaration of war, the end of a research). Scoring by rollouts to the deadline makes it possible to cut each node at a random date, since nodes cut at different dates remain comparable.

""" + blk("def:randcut", comment=False) + blk("prop:randcut", comment=False) + r"""
The pairs (cut date, continuation value) collected over the nodes also give a picture of how the value depends on timing. The effect on the engine has not been measured; the planned test compares windows $w=0$, $30$ and $90$ days at equal budget (\texttt{hoi/rollout\_tree.py}, parameter \texttt{jitter\_days}).

\subsection*{Which method}
The funnel needs only the ability to simulate a whole policy; its statistical meaning is exact (Proposition~\ref{prop:funnel}) and it accepts any generator of candidates. The tree is preferable when decisions are sequential and the early phases matter: it shares prefixes (Example~\ref{ex:treecost} in Appendix~\ref{app:examples} gives the cost on the engine, about $40\%$ below a flat search of equal candidates) at the price of $R$ rollouts per node. The earlier beam ranked on an intermediate indicator is kept only to generate candidates for a funnel. All three are interchangeable in the two-loop procedure, which needs only candidates; which is more efficient on the real engine has not been measured, and the comparison of the tree with a flat search of equal budget remains to be run (Section~\ref{sec:status}).
""")

# ============================== R4 : sections 5 et 6 ==============================
add(r"""\section{The two loops and their guarantee}\label{sec:loop}
The search of Section~\ref{sec:search} and the calibration of Section~\ref{sec:fit} are alternated, with audits in the game as the only contact with the truth.

""" + blk("def:bilevel", comment=False) + blk("proc:loops", comment=True).replace(
    "by a funnel (Definition~\ref{def:funnel}) or by a checkpointed tree (Remark~\ref{rem:treeplace}), which are interchangeable here,",
    "by a funnel or by a checkpointed tree (Section~\ref{sec:search}), which are interchangeable here,") + r"""
\subsection*{Stopping}
""" + blk("def:stop", comment=False) + blk("thm:stop", comment=True) + r"""
\subsection*{Convergence}
The question is whether the simulator can be made to behave like the game and the policy found in it be optimal in the game, for a fixed objective $\omega$. The theorem below answers in value, under four explicit assumptions, and says by how much the answer degrades when they fail.

""" + blk("ass:conv", comment=False) + blk("thm:conv", comment=False) + r"""
\emph{Reading.} The convergence is of values, not of parameters: $\hat\psi_k$ need not converge to anything. If a mechanism of the game is missing from the registry or the code, $\nu>0$ and $2\nu$ cannot be reduced by more calibration, only by repairing the code or adding registry entries (Procedure~\ref{proc:expand}). The fill distance $h_k$ decreases like $N_k^{-1/D}$, so with the few audits a one-hour game permits the supremum in (i) cannot be certified over the whole space (Figure~\ref{fig:fill}); this is why the audit rule adds an exploration term, and why Theorem~\ref{thm:stop} is stated on a set of audited candidates.

\subsection*{Accuracy at each iteration, certificate, rate}
Nothing in Theorem~\ref{thm:conv} is specific to the game: $f_{\mathrm H}$ may be any black box with scores in $[0,1]$ and $f_{\mathrm A}(\cdot;\psi)$ any family of cheap models of it. Write $\Delta_\psi=\JH-\JA(\cdot;\psi)$, $L_\Delta(\psi)$ for its Lipschitz constant ($\le L_{\mathrm H}+L_{\mathrm A}$, and often much less since what Athena reproduces correctly cancels), and $\rho_k(\psi)=\max_{a\in\mathcal A_k}|\hat J_{\mathrm H}(a)-\JA(a;\psi)|$ for the audited residual, which is observed.

""" + blk("prop:fit", comment=True) + blk("prop:cert", comment=True) + blk("cor:finite", comment=True) + blk("prop:rate", comment=False) + blk("rem:rate", comment=False) + blk("prop:paramconv", comment=True) + r"""
\subsection*{What can be computed}
""" + blk("rem:estimation", comment=False) + r"""
\subsection*{A guarantee local to a policy class}
Theorem~\ref{thm:conv} holds with $\Theta$ replaced by any subset $U\subset\Theta$ in (H1)--(H3), with the supremum over $U$, and then concerns the best policy of $U$. The fill distance of $U$ can be small when that of $\Theta$ cannot. An example is the class $U_\kappa$ of policies that differ from a reference policy on at most $\kappa$ slots with at most $q$ values each: it has $\sum_{j\le\kappa}\binom mj(q-1)^j\le(mq)^\kappa$ elements, polynomial in the number of slots $m$ for fixed $\kappa$, so auditing all of them gives $h=0$, no covering term, and $\delta_k=\nu+2t_k$. For the schema of Section~\ref{sec:fit} ($m=58$) and $q=3$ this is $1+58\cdot2=117$ policies for $\kappa=1$. This is the formal form of the observation that a human changes a few decisions, not fifty, and it is the only form of guarantee that the audit budgets of a one-hour game can reach; its price is that the policy is optimal among small deviations of the reference policy only.

""" + blk("tab:guar", comment=False) + r"""
\section{Opposing players}\label{sec:adv}
Up to here the opponents of the player were part of the random element $\xi$: their decisions come from the scripted behaviour of the game, the seed fixing the draws. In a non-historical game, and against human players, the behaviour of the opponents is an object the value depends on, not noise to average away without a model.

""" + blk("def:opp", comment=False) + blk("prop:opp", comment=True) + blk("def:cover", comment=False) + blk("prop:human", comment=True) + r"""
Reactions are part of the policy: the choices are functions $\pi_\theta(o_t)$ of the filtered observation, for example a rule that changes the production mix when the opponent's observed forces change, so the optimum is a strategy in the game-theoretic sense and not a fixed build order. The engine constants $\psi$ describe mechanics that do not depend on who plays and are calibrated once on scripted behaviours; the behaviour of a human is not a constant of the code and enters through $\mathcal B$ and through audits of pairs $(a,\beta)$. A worked example on a black box, and the state of the non-historical mode in the code, are in Appendix~\ref{app:examples}.
""")

# ============================== R5 : sections 7 et 8 ==============================
add(r"""\section{Experiments}\label{sec:experiments}
The statements are tested against problems whose truth is known by construction: a hidden copy of the engine (Section~\ref{sec:planted}) and a closed-form black box (Section~\ref{sec:generic}); Section~\ref{sec:checks} lists the checks of the code. The results concern the method and its implementation. They say nothing about whether Athena resembles the real game, and they do not establish that Assumption~\ref{ass:conv} holds for it. The earlier campaigns on the real game are in Appendix~\ref{app:earlier}.

\subsection{Synthetic control game}\label{sec:planted}
\emph{Protocol.} The hidden engine $f_{\mathrm H}$ is a copy of Athena in which two engine constants are secretly changed, the construction speeds of civilian and of military factories (secrets $1.25$ and $1.15$, bounds $[0.8,1.5]$); the method starts from $\psi=\mathbf1$ and sees only the scores of the games it chooses to play. Realizability holds by construction ($\nu=0$), so the experiment isolates the calibration and the loop from the question whether Athena is the game. The window is 1936-01 to 1937-07 (about $100$\,s per campaign) and the objective is $Z=0.5\min(1,F/160)+0.25\min(1,P/3000)+0.25\min(1,D/100)$ ($F$ factories, $P$ aircraft, $D$ divisions at the end date), because the composite score of Germany does not depend on the industrial constants on so short a window. Each run has $4$ iterations of $4$ audits. After the loop the hidden engine is opened and compared with: the error of $\hat\psi$; the error of Athena on ten policies never audited; and the value of the returned policy against the best of $46$ reference policies (a sample, not the true optimum).

\begin{table}[htbp]\centering\small
begin{tabular}{@{}cp{4.6cm}ccccc@{}}
\hline
run & variant & games & civilian error & military error & error on unaudited & reduction\\
\hline
 & start $\psi=\mathbf 1$ & -- & $-0.25$ & $-0.15$ & $0.0265$ & $1$\\
1 & worst case, $3$ games per audit, no penalty & $482$ & $-0.010$ & $-0.020$ & $0.0047$ & $5.7$\\
2 & penalized, $10$ games per audit & $594$ & $-0.129$ & $+0.016$ & $0.0087$ & $3.0$\\
3 & as 2, audits chosen for sensitivity to the civilian speed & $583$ & $-0.122$ & $+0.027$ & $0.0059$ & $4.5$\\
4 & as 2, score of Athena averaged over $3$ seeds & $1\,108$ & $-0.118$ & $+0.044$ & $0.0080$ & $3.6$\\
\hline
\end{tabular}
\caption{Synthetic control game ($\nu=0$): estimate minus true value for each constant, mean absolute error of Athena on ten policies never audited, and the factor by which that error is below the one of the starting constants. The games column counts the games of the loop.}\label{tab:r5runs}
\end{table}
\emph{Result.} Every run predicts unaudited policies three to six times better than the uncalibrated simulator, and every run returns the same final policy, equal to the best of the reference policies. The first run recovers both constants to within $2\%$. The certificate is vacuous in all runs: with $3$ games per audit $t_k\approx1$, so $\hat\delta_k\approx2$ and test C1 never holds although the observed discrepancy is $0.014$; a useful certificate ($t_k\le0.12$ with $16$ audits) needs about $224$ games per audit, some $3\,600$ games, about $15$ hours on $12$ cores (Appendix~\ref{app:examples}, Example~\ref{ex:plantedbound}).

\emph{The penalized runs recover the civilian speed worse.} They use more games per audit yet end $0.12$ to $0.13$ away from the truth. Three explanations were tested in turn. (1) The constant is not detectable on this window: refuted, since a direct sweep (Figure~\ref{fig:identif}) shows that going from $1.12$ to $1.25$ changes the score by $0.005$ to $0.012$ against a standard error of $0.0013$ for $10$ games, and run 3, with audits chosen for sensitivity, did not improve. (2) The score of Athena on one seed is too noisy ($0.0043$, the order of the effect): run 4 averaged it over $3$ seeds without improvement, so this is not the main cause. (3) The penalty is too strong: $\lambda$ was computed with $s=0.15$, the noise of the generic black box, whereas the noise measured on this engine is $0.0043$, so the penalty was about $1\,200$ times too large and pulled $\psi_{\mathrm{civ}}$ toward $1$. A fifth run with the measured noise is under way; until it ends, explanation (3) is the likeliest but not established. The lesson stands either way: the noise $s$ must be measured on the engine before $\lambda$ is fixed.

\subsection{Generic black box}\label{sec:generic}
\emph{Protocol.} The policy is $u\in[0,1]^D$. The simulator is $\JA(u;\psi)=0.9\exp\bigl(-\tfrac1D\sum_i a_i(\psi)(u_i-c_i-(\psi_3-1)d_i)^2\bigr)$, with $a_i=\alpha_i\psi_1$ on the first half of the coordinates and $\alpha_i\psi_2$ on the second half; $\psi_1,\psi_2$ change how sharply the value falls away from the optimum and $\psi_3$ moves the optimum. The game is $\JH(u)=\JA(u;\psi^\star)+\nu\,b(u)$ with hidden $\psi^\star=(1.5,0.6,1.8)$ and a bump $b$, $|b|\le1$, outside the simulator's family; a game returns $\JH+0.15\,\varepsilon$ clipped to $[0,1]$ (the value $0.15$ is a guess of the order of magnitude). $\JH$ is closed form, so regret and supremum discrepancy are exact. $D\in\{3,6,12\}$, $\nu\in\{0,0.05\}$, $6$ audits of $50$ games per iteration, $8$ iterations ($B=2400$ games), $20$ repetitions. Baselines at equal budget: no calibration, and direct search ($B/50$ random policies played in the game; a stronger direct method such as Bayesian optimization was not run). This black box is the easiest case: smooth, one maximum, no interactions.

""" + blk("tab:generic", comment=False) + r"""
\emph{Result.} For $\nu=0$ the supremum discrepancy falls from $0.2$--$0.25$ to $0.04$, the noise of $50$ games, and the regret to $0.001$--$0.002$ within four iterations for every $D$, against $0.12$--$0.14$ without calibration. For $\nu=0.05$ the floor is the model error: the discrepancy stops near $0.09$--$0.10$, consistent with $\nu+2t_k$, and more audits do not remove it (Theorem~\ref{thm:conv}). The simulator pays off as $D$ grows: direct search loses $0.03$, $0.07$, $0.14$ for $D=3,6,12$ while the calibrated method has regret $0.001$ for $\nu=0$, since calibration has $3$ unknowns whatever $D$ is. The parameter is recovered less precisely than the values ($0.15$--$0.23$): the worst-case criterion follows the noise of the single worst audit and $\psi_1,\psi_2$ are weakly identified. This motivates the penalized criterion.

\emph{Worst case or penalized.} With $D=6$, $72$ audits ($3600$ games) and $10$ repetitions the penalized criterion is better at every budget: for $\nu=0$ the parameter error is $0.07$ against $0.22$, the supremum discrepancy $0.018$ against $0.040$ and the regret $1.5\times10^{-4}$ against $10^{-3}$; for $\nu=0.05$ the errors are $0.18$ against $0.31$ and the regrets about equal ($0.028$, $0.033$). The criteria answer different questions (the worst-case one controls the $\delta_k$ of the theorem, the penalized one the estimate of $\psi$), so $\hat\psi$ is estimated penalized and $\delta_k$ reported from the measured discrepancy.

\emph{Rate and certificate.} With $\nu=0.05$ and $12\,000$ games (Figure~\ref{fig:r2b}) the discrepancy falls quickly to $0.077$--$0.091$ ($1.5$ to $1.8$ times $\nu$) and then stays there; the rate $B^{-1/(D+2)}$ of Proposition~\ref{prop:rate} is not observable because it concerns the excess over $\nu$, here dominated by the bias of the least-squares estimate in presence of model error. With $400$ games per audit ($t_k=0.095$) the certificate $2\hat\delta_k$ has median $1.5$--$1.7$ at the last iteration, above the range of $Z$; it covers the observed regret in all $32$ runs and is below $1$ in two (Figure~\ref{fig:cert}). Of the median $\hat\delta_k\approx0.8$, $2t_k=0.19$ and a measured discrepancy of $0.1$ are accounted for; the remaining $0.5$ is the Lipschitz term, which overestimates the slope from noisy pairs of audits. The certificate is therefore correct but vacuous at these budgets; a useful one needs a better handle on the Lipschitz constant or the certificate of Proposition~\ref{prop:cert}, which uses the measured residual of the chosen policy.

\emph{Harder black box.} A second mode, an interaction between coordinates, a sawtooth model error of amplitude $2\nu$, noise growing when the score is low, and a nonlinear dependence on $\psi$. With $D=6$ ($12$ iterations, $8$ repetitions, $3600$ games) the simulator cannot be calibrated (estimates reach the bounds, discrepancy $0.3$), yet the loop returns a policy with regret $0.063$ (worst case) and $0.020$ (penalized) against $0.200$ without calibration and $0.066$ for direct search: the audits correct the ranking where it matters, not the values, which is the situation of Theorem~\ref{thm:rank}. For $D=12$ the regrets are negative because the reference optimum is a local maximum of a multimodal function and not comparable with the smooth case. The certified quantities are vacuous there, so conclusions rest on direct audits of the policy.

\subsection{Checks of the code}\label{sec:checks}
""" + blk("tab:checks", comment=False) + r"""
None of this establishes that Assumption~\ref{ass:delta} or~\ref{ass:conv} holds for the game, nor the values of $\sigma_{\mathrm H}$ and $\delta_k$ on it.

\section{Discussion}\label{sec:discussion}
\paragraph{What is established and what is not.}
\begin{center}\small
begin{tabular}{@{}p{4.2cm}p{5.4cm}p{4.6cm}@{}}
\toprule
Statement & Status & Where\tabularnewline
\midrule
Loss $\le2\delta_{\mathrm{rank}}$, closed form, finite-sample certificate & proved & Sec.~\ref{sec:transfer}\tabularnewline
Convergence to $2\nu$, bound at each finite $k$, accuracy of each fit & proved under H1--H4; H1--H4 not checked for the real game & Sec.~\ref{sec:loop}\tabularnewline
Calibration recovers hidden constants; predicts unaudited policies $3$--$6\times$ better & observed on the synthetic control game ($\nu=0$) & Sec.~\ref{sec:planted}\tabularnewline
Certificate is correct but vacuous at the budgets used & observed & Sec.~\ref{sec:generic}\tabularnewline
Penalty scale explains the penalized runs & likeliest, fifth run pending & Sec.~\ref{sec:planted}\tabularnewline
Calibration by rank; random cut dates; tree against flat search; $\nu>0$ on the engine & specified, not run & Secs.~\ref{sec:fit}, \ref{sec:search}\tabularnewline
Athena resembles the real game & not established; needs audits in the game & Appendix~\ref{app:earlier}\tabularnewline
\bottomrule
\end{tabular}
\end{center}

""" + span(B + "section{What transfers to other war games}", B + "section{Directions}").replace(B + "section{What transfers to other war games}" + B + "label{sec:transfer}", B + "subsection{Other war games}" + B + "label{sec:othergames}").replace("sec:transfer", "sec:othergames").replace("statistics of Part~" + B + "ref{part:math}", "statistics of Section~" + B + "ref{sec:transfer}") + r"""
\subsection{Directions}\label{sec:directions}
""" + span(B + "section{Directions}", B + "clearpage" + NL + B + "appendix").split(NL, 1)[1].replace("Part~" + B + "ref{part:math}", "Section~" + B + "ref{sec:transfer}"))

# ============================== R6 : annexes ==============================
def sec_span(title_start, next_start):
    return span(B + "section{" + title_start, B + next_start)

add(B + "clearpage" + NL + B + "appendix" + r"""
\section{Statistical complements}\label{app:stat}
Facts used by the procedures but not by the theorems of the body.

""" + blk("rem:scope", comment=False) + blk("def:wilson") + blk("prop:paired") + blk("prop:bonf") + blk("def:equiv", comment=False) + blk("prop:tost") + blk("def:spearman", comment=False) + blk("def:cusum", comment=False) + blk("def:cvar", comment=False) + blk("def:halving", comment=False) + blk("def:heur", comment=False) + blk("def:resid", comment=False) + blk("def:meta", comment=False) + blk("def:diff", comment=False) + blk("def:rob", comment=False) + blk("prop:rob", comment=False) + r"""
\section{The score of Germany, validation levels and optimum}\label{app:zger}
""" + span(B + "begin{definition}[Composite score $Z_{\mathrm{GER}}$]", B + "part{Mathematical tools}").split("% ====")[0] + NL + span(B + "section{Validation levels}", B + "part{What is adjusted").replace(B + "section{Validation levels}", B + "subsection{Validation levels}").replace(B + "section{Existence and non-uniqueness}", B + "subsection{Existence and non-uniqueness}") + r"""
\section{Implementation}\label{sec:impl}
""" + span(B + "section{Implementation}" + B + "label{sec:impl}", B + "section{Non-historical play and opposing players}").split(NL, 1)[1].split("% ====")[0] + r"""
\section{Definitions, examples and details}\label{app:examples}
Material the body refers to but does not need to read through.

""" + blk("def:pomdp", comment=False) + blk("def:novelty", comment=False) + blk("def:sens", comment=False) + blk("prop:ident") + blk("prop:laplace") + blk("ex:budget", comment=False) + blk("ex:sens", comment=False) + blk("ex:schema", comment=False) + blk("ex:plantedbound", comment=False) + blk("ex:treecost", comment=False) + blk("rem:repro", comment=False) + blk("ex:growth", comment=False) + blk("ex:adv", comment=False) + blk("rem:nh1", comment=False) + r"""
\section{Earlier experiments with the real game}\label{sec:status}\label{app:earlier}
""" + span(B + "section{Earlier experiments with the real game}" + B + "label{sec:status}", B + "part{Beyond this game").split(NL, 1)[1] + NL + OLD[OLD.index(B + "section{Figures}" + B + "label{app:figures}"):OLD.index(B + "begin{thebibliography}")])
