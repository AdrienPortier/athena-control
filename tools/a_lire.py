"""Recopie dans A_LIRE/ les deux PDF à lire : le papier et son résumé d'une page.

    python tools/a_lire.py        # après chaque compilation"""
import os
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for source, name in (("paper_outline.pdf", "1_papier.pdf"), ("resume_1page.pdf", "2_poster_une_page.pdf")):
    shutil.copyfile(os.path.join(ROOT, "docs", source), os.path.join(ROOT, "A_LIRE", name))
    print(name)
