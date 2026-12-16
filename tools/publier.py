"""Recopie à la racine le papier, le poster et l'image du poster affichée sur la page GitHub.

    python tools/publier.py        # après chaque compilation (pdftoppm requis)"""
import os
import shutil
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for source, name in (("paper_outline.pdf", "Papier.pdf"), ("resume_1page.pdf", "Poster.pdf")):
    shutil.copyfile(os.path.join(ROOT, "docs", source), os.path.join(ROOT, name))
subprocess.run(["pdftoppm", "-png", "-r", "110", "-singlefile", os.path.join(ROOT, "Poster.pdf"),
                os.path.join(ROOT, "docs", "figures", "poster")], check=True)
