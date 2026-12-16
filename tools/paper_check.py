r"""Vérifications du papier (docs/paper_outline.tex et docs/sections/*.tex).

    python tools/paper_check.py           # tout, compilation comprise (environ 1 min)
    python tools/paper_check.py --fast    # sans compiler (utilisé par le hook de commit)

Les règles vérifiées sont celles de docs/CLAUDE.md :
  1. numbers.tex à jour (tools/paper_numbers.py --check) ;
  2. le corps ne cite aucune définition, proposition, etc. placée en annexe ;
  3. mots interdits ;
  4. notations en collision ;
  5. chaque expérience a ses quatre parties et sa ligne dans la table des expériences ;
  6. (sans --fast) compilation sans erreur ni référence indéfinie ;
  8. source dans le titre : un énoncé (définition, proposition, théorème...) précédé, dans son paragraphe, d'une
     citation doit citer sa source dans son titre, [Titre, \citealp{...}] ou [Titre, after \citealp{...}] ;
  7. base conservée : on itère sur le papier, on ne le refait pas. Si l'arbre de travail perd plus
     de 15 % des énoncés (def/prop/thm/...) ou des sections du dernier commit, c'est une erreur,
     sauf avec --refonte, à n'utiliser qu'après accord explicite de l'utilisateur.
Sort avec le code 1 au premier groupe d'erreurs, sinon affiche les avertissements et 0.
"""
import os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, 'docs')
MASTER = os.path.join(DOCS, 'paper_outline.tex')
BS = '\\'


def expand(path):
    src = open(path, encoding='utf-8').read()
    def sub(m):
        p = os.path.join(DOCS, m.group(1) + ('' if m.group(1).endswith('.tex') else '.tex'))
        if m.group(1).endswith('links'):
            return ''                     # generated cross-references, not text
        return expand(p) if os.path.exists(p) else m.group(0)
    return re.sub(re.escape(BS) + r'input\{([^}]+)\}', sub, src)


def strip_comments(s):
    return re.sub(r'(?<!\\)%.*', '', s)


errors, warnings = [], []
tex = strip_comments(expand(MASTER))
body_end = tex.index(BS + 'appendix') if BS + 'appendix' in tex else len(tex)
body, appendix = tex[:body_end], tex[body_end:]

# 1. numbers
r = subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'paper_numbers.py'), '--check'], capture_output=True, text=True)
if r.returncode:
    errors.append('numbers: ' + r.stdout.strip())
r = subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'paper_links.py'), '--check'], capture_output=True, text=True)
if r.returncode:
    errors.append('links: ' + r.stdout.strip())
elif r.stdout.strip():
    warnings.append('links: ' + r.stdout.strip())

# 2. body citing statements of the appendix
labels = {}
for m in re.finditer(re.escape(BS) + r'label\{([^}]+)\}', tex):
    labels[m.group(1)] = m.start()
for m in re.finditer(re.escape(BS) + r'exper\{[^}]*\}\{([^}]+)\}', tex):
    labels[m.group(1)] = m.start()
STATEMENT = ('def:', 'prop:', 'thm:', 'lem:', 'cor:', 'ass:', 'proc:', 'rem:')
for m in re.finditer(re.escape(BS) + r'(?:ref|eqref)\{([^}]+)\}', body):
    for key in m.group(1).split(','):
        if key not in labels:
            errors.append('undefined label: ' + key)
        elif labels[key] >= body_end and key.startswith(STATEMENT):
            ctx = body[max(0, m.start() - 70):m.start() + 30].replace('\n', ' ')
            errors.append('body cites a statement of the appendix (%s): ...%s...' % (key, ctx))
        elif labels[key] > m.start() and key.startswith(('def:',)):
            ctx = body[max(0, m.start() - 50):m.start() + 30].replace('\n', ' ')
            warnings.append('definition used before it is given (%s): ...%s...' % (key, ctx))

# 3. forbidden words
for pat, why in [(r'(?i)\bregret', 'say "gap to the optimum", G^\\star'),
                 (r'\\Delta\^\\star|\\Delta\^\*', 'the gap is G^\\star; Delta is J_H - J_A'),
                 (r'(?i)\breconstructed\b', 'mark expectations written after the run with $^\\dagger$'),
                 # docs/CLAUDE.md rule 7 ter: no run-in headings, no stock phrases
                 (r'\\paragraph\{', 'no run-in heading: use a section or a sentence'),
                 (r'(?i)\bthis is why\b|\bwhich is why\b', 'style: say the reason in the sentence'),
                 (r'(?i)\bthe price (is|of)\b|\bat no cost\b|\bin other words\b|\btwo lessons\b', 'style: stock phrase'),
                 (r'(?i)\bwhich is what\b|\bis what (makes|sends|rejects|protects|the)\b', 'style: "X is what Y"')]:
    for m in re.finditer(pat, tex):
        errors.append('forbidden (%s): ...%s...' % (why, tex[max(0, m.start() - 40):m.start() + 30].replace('\n', ' ')))

# 4. notation collisions (see the table in docs/CLAUDE.md)
for pat, why in [(r'V\(\\nu\)|node \$\\nu', 'a node of the tree is \\chi; \\nu is the model error'),
                 (r'\\Psi_J\b|\\Psi_\{J', 'the active set is \\mathcal J'),
                 (r'\|J\|', 'the active set is \\mathcal J'),
                 (r'(?<!\\mathcal )(?<![\\A-Za-z_{])L\(\\psi', 'the calibration loss is \\mathcal L'),
                 (r'\\nu\(\\theta\)', 'novelty is \\mathrm{nov}')]:
    for m in re.finditer(pat, tex):
        errors.append('notation (%s): ...%s...' % (why, tex[max(0, m.start() - 40):m.start() + 30].replace('\n', ' ')))

# 5. experiments
exps = list(re.finditer(re.escape(BS) + r'exper\{([^}]*)\}\{([^}]+)\}', tex))
tab = tex[tex.index('label{tab:explist}') - 6000:tex.index('label{tab:explist}')] if 'label{tab:explist}' in tex else ''
for i, m in enumerate(exps):
    nxt = [tex.find(BS + x, m.end()) for x in ('subsection', 'section')]
    end = exps[i + 1].start() if i + 1 < len(exps) else min(x for x in nxt if x > 0)
    block = tex[m.end():end]
    # four paragraphs without run-in labels (the author found the italic labels robotic, 12/12/2026): the first asks a question,
    # then the setting, the prediction and the result, which cites a figure or a table
    paras = [q for q in re.split(r'\n\s*\n', block.split(BS + 'begin{figure}')[0]) if q.strip()]
    if len(paras) < 4:
        errors.append('experiment %s has %d paragraphs, not the four of Question, Setting, Prediction, Result' % (m.group(2), len(paras)))
    elif '?' not in paras[0]:
        errors.append('experiment %s does not open on its question' % m.group(2))
    if not re.search(re.escape(BS) + r'ref\{(fig|tab):', block):
        errors.append('experiment %s cites no figure or table' % m.group(2))
    if tab and r'\ref{%s}' % m.group(2) not in tab:
        errors.append('experiment %s is missing from tab:explist' % m.group(2))

# 8. a statement that comes from another paper cites it in its title
ENV = r'(theorem|proposition|definition|lemma|corollary|procedure)'
for m in re.finditer(re.escape(BS) + r'begin\{' + ENV + r'\}\[((?:[^\[\]]|\[[^\]]*\])*)\]', body):
    title = m.group(2)
    before = body[max(0, m.start() - 900):m.start()]
    para = re.split(r'\n\s*\n|' + re.escape(BS) + r'end\{\w+\}', before)[-1]
    para = ' '.join(re.split(r'(?<=[.;])\s+', para)[-2:])        # the last two sentences introduce the statement
    if 'cite' in para and 'cite' not in title:
        errors.append('statement "%s" follows a citation but does not cite its source in its title: [%s, \\citealp{...}]' % (title[:50], title[:30]))

# 7. keep the base: compare statements and sections with the last commit
def head_sections():
    r = subprocess.run(['git', 'ls-tree', '--name-only', 'HEAD', 'docs/sections/'], cwd=ROOT, capture_output=True, text=True)
    out = ''
    for f in r.stdout.split():
        if f.endswith('.tex') and not f.endswith('numbers.tex'):
            out += subprocess.run(['git', 'show', 'HEAD:' + f], cwd=ROOT, capture_output=True, text=True, encoding='utf-8', errors='replace').stdout
    return strip_comments(out)
def inventory(t):
    st = set(m.group(1) for m in re.finditer(re.escape(BS) + r'label\{([^}]+)\}', t) if m.group(1).startswith(STATEMENT))
    se = len(re.findall(re.escape(BS) + r'(?:sub)?section\{', t))
    return st, se
old_st, old_se = inventory(head_sections())
new_st, new_se = inventory(tex)
lost = sorted(old_st - new_st)
if old_st and '--refonte' not in sys.argv:
    if len(lost) > 0.15 * len(old_st) or new_se < 0.85 * old_se:
        errors.append('base: %d of %d statements and %d -> %d sections lost since the last commit (%s). '
                      'Iterate on the paper instead of rewriting it; use --refonte only with the user\'s explicit OK.'
                      % (len(lost), len(old_st), old_se, new_se, ', '.join(lost[:12])))
    elif lost:
        warnings.append('statements removed since the last commit: ' + ', '.join(lost))

# 6. compilation
if '--fast' not in sys.argv:
    for _ in range(2):
        subprocess.run(['pdflatex', '-interaction=nonstopmode', 'paper_outline.tex'], cwd=DOCS, capture_output=True)
    log = open(os.path.join(DOCS, 'paper_outline.log'), encoding='latin-1').read()
    for line in log.splitlines():
        if line.startswith('!') or 'undefined' in line:
            errors.append('latex: ' + line.strip())
    pages = re.search(r'Output written on paper_outline.pdf \((\d+) pages', log)
    print('compiled:', pages.group(1) + ' pages' if pages else 'NO OUTPUT')
    if not pages:
        errors.append('latex: no PDF written')

for w in warnings:
    print('warning:', w)
for e in errors:
    print('ERROR:', e)
print('%d experiments, %d labels, %d errors, %d warnings' % (len(exps), len(labels), len(errors), len(warnings)))
sys.exit(1 if errors else 0)
