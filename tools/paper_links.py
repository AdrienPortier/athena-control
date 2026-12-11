r"""Liens de chaque énoncé du papier : où est sa preuve, où il sert.

Chaque théorème, proposition ou corollaire est suivi de \stmtlinks{label}, qui affiche « Proof: Appendix A,
p. N. Used in: ... » ; les preuves sont toutes en annexe, chacune titrée « Proof of ...\ref{label} » avec
\pflabel{label}. Ce script lit le
papier, trouve pour chaque énoncé les endroits du corps qui le citent (l'énoncé, l'expérience ou la section qui
contient la référence) et écrit docs/sections/links.tex.

    python tools/paper_links.py          # régénère links.tex
    python tools/paper_links.py --check  # échoue si links.tex n'est pas à jour
"""
import os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, 'docs')
OUT = os.path.join(DOCS, 'sections', 'links.tex')
BS = '\\'
KIND = {'thm': 'Theorem', 'prop': 'Proposition', 'cor': 'Corollary', 'lem': 'Lemma', 'def': 'Definition',
        'proc': 'Procedure', 'exp': 'Experiment', 'sec': 'Section', 'part': 'Part', 'app': 'Appendix', 'ass': 'Assumption'}
RESULT = ('thm:', 'prop:', 'cor:', 'lem:')


def expand(path):
    s = open(path, encoding='utf-8').read()
    return re.sub(re.escape(BS) + r'input\{([^}]+)\}',
                  lambda m: expand(os.path.join(DOCS, m.group(1) + ('' if m.group(1).endswith('.tex') else '.tex'))), s)


def strip(s):
    return re.sub(r'(?<!\\)%.*', '', s)


def build():
    tex = strip(expand(os.path.join(DOCS, 'paper_outline.tex')))
    body_end = tex.index(BS + 'appendix') if BS + 'appendix' in tex else len(tex)
    # containers: statements (begin..end), experiments, sections
    stm = []
    for m in re.finditer(re.escape(BS) + r'begin\{(theorem|proposition|corollary|lemma|definition|procedure|assumption)\}(\[(?:[^\[\]]|\[[^\]]*\])*\])?\s*' + re.escape(BS) + r'label\{([^}]+)\}', tex):
        end = tex.index(BS + 'end{' + m.group(1) + '}', m.end())
        stm.append((m.start(), end, m.group(3)))
    marks = []                                         # (position, label) of experiments and sections
    for m in re.finditer(re.escape(BS) + r'exper\{[^}]*\}\{([^}]+)\}', tex):
        marks.append((m.start(), m.group(1)))
    for m in re.finditer(re.escape(BS) + r'(?:sub)?section\*?\{(?:[^{}]|\{[^{}]*\})*\}\s*' + re.escape(BS) + r'label\{([^}]+)\}', tex):
        marks.append((m.start(), m.group(1)))
    marks.sort()
    results = [l for _, _, l in stm if l.startswith(RESULT)]
    # proofs: in the appendix, one proof per statement or a joint one, each titled "Proof of ...\ref{label}"
    proof = {}
    for m in re.finditer(re.escape(BS) + r'begin\{proof\}\[Proof of ((?:[^\[\]]|\[[^\]]*\])*)\]', tex[body_end:]):
        for l in re.findall(re.escape(BS) + r'ref\{([^}]+)\}', m.group(1)):
            proof.setdefault(l, 'appendix')
    used = {l: [] for l in results}
    for m in re.finditer(re.escape(BS) + r'(?:ref|eqref)\{([^}]+)\}', tex[:body_end]):
        l = m.group(1)
        if l not in used:
            continue
        p = m.start()
        inside = [s for s in stm if s[0] <= p <= s[1]]
        if inside:
            c = inside[-1][2]
        else:
            prev = [lab for q, lab in marks if q <= p]
            c = prev[-1] if prev else None
        if c and c != l and c not in used[l]:
            used[l].append(c)
    return results, proof, used


def render(results, proof, used):
    out = ['% généré par tools/paper_links.py : ne pas éditer à la main']
    for l in results:
        refs = []
        for c in used[l]:
            k = c.split(':')[0]
            refs.append('%s~\\ref{%s}' % (KIND[k], c) if k in KIND else '\\ref{%s}' % c)
        pr = r'\textit{Proof:} Appendix~\ref{app:proofs}, p.~\pageref{pf:%s}.' % l if proof.get(l) else r'\textit{Proof:} none.'
        line = pr                                   # the author asked for the proof only, no 'Used in'
        out.append(r'\expandafter\def\csname stmtline@%s\endcsname{%s}' % (l, line))
    return '\n'.join(out) + '\n'


if __name__ == '__main__':
    results, proof, used = build()
    txt = render(results, proof, used)
    if '--check' in sys.argv:
        old = open(OUT, encoding='utf-8').read() if os.path.exists(OUT) else ''
        missing = [l for l in results if l not in proof]
        orphans = [l for l in results if not used[l]]
        msg = []
        if old != txt:
            msg.append('links.tex is stale: run python tools/paper_links.py')
        if missing:
            msg.append('statements without a proof: ' + ', '.join(missing))
        if orphans:
            msg.append('statements cited nowhere else: ' + ', '.join(orphans))
        print('; '.join(msg))
        sys.exit(1 if (old != txt or missing) else 0)
    open(OUT, 'w', encoding='utf-8').write(txt)
    print('wrote', OUT, len(results), 'statements;', 'no proof:', [l for l in results if l not in proof], 'cited nowhere:', [l for l in results if not used[l]])
