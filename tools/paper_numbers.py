r"""Nombres du papier générés depuis les résultats archivés.

Chaque entrée de NUMBERS donne une macro LaTeX, le fichier JSON d'où vient la valeur,
une fonction qui l'extrait et un format. Le script écrit docs/sections/numbers.tex ;
le texte cite \numXxx au lieu de recopier la valeur, si bien qu'un run refait met le
papier à jour et qu'un nombre ne peut pas diverger de son run.

    python tools/paper_numbers.py          # régénère numbers.tex
    python tools/paper_numbers.py --check  # échoue si numbers.tex n'est pas à jour

Pour ajouter un nombre : une ligne dans NUMBERS, puis remplacer la valeur dans le .tex
par la macro. Les noms de macro sont en lettres seulement (contrainte de LaTeX).
"""
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'docs', 'sections', 'numbers.tex')


def load(rel):
    with open(os.path.join(ROOT, rel), encoding='utf-8') as f:
        return json.load(f)


# macro, fichier, extraction, format
NUMBERS = [
    # Expérience « opponent of uncertain behaviour » (exp:adv), tools/mini_adv.py
    ('numAdvDelta', 'output/mini/adv.json', lambda d: d['delta'], '{:.3f}'),
    ('numAdvTwoDelta', 'output/mini/adv.json', lambda d: 2 * d['delta'], '{:.2f}'),
    ('numAdvEpsB', 'output/mini/adv.json', lambda d: d['epsB'], '{:.2f}'),
    ('numAdvSupMu', 'output/mini/adv.json', lambda d: d['sup_mu'], '{:.4f}'),
    ('numAdvSupHuman', 'output/mini/adv.json', lambda d: d['sup_human'], '{:.2f}'),
]


def render():
    lines = ['% Généré par tools/paper_numbers.py, ne pas éditer à la main.']
    for name, rel, get, fmt in NUMBERS:
        assert re.fullmatch(r'num[A-Za-z]+', name), name
        lines.append('\\newcommand{\\%s}{%s}%% %s' % (name, fmt.format(get(load(rel))), rel))
    return '\n'.join(lines) + '\n'


def main():
    text = render()
    if '--check' in sys.argv:
        cur = open(OUT, encoding='utf-8').read() if os.path.exists(OUT) else ''
        if cur != text:
            print('numbers.tex is out of date: run python tools/paper_numbers.py')
            sys.exit(1)
        print('numbers.tex up to date (%d numbers)' % len(NUMBERS))
        return
    with open(OUT, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    print('wrote', OUT, '(%d numbers)' % len(NUMBERS))


if __name__ == '__main__':
    main()
