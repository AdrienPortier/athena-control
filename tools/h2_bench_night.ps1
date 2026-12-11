# Banc du moteur répliqué pour une nuit : l'arbre puis l'optimisation bayésienne, 96 campagnes chacune, graine 0.
# Durée estimée : 13 à 14 h sur le Ryzen 5 3600 (6 cœurs, 12 fils). Ne pas lancer HOI4 pendant ce temps.
# Journaux : output/h2bench/bench_tree_B96_s0.log et bench_bo_B96_s0.log
$env:WORKERS = "12"; $env:PYTHONWARNINGS = "ignore"; $env:PYTHONHASHSEED = "0"
Set-Location (Split-Path $PSScriptRoot -Parent)
python tools/h2_bench.py run tree 96 0 *> output/h2bench/night_tree.out
python tools/h2_bench.py run bo 96 0 *> output/h2bench/night_bo.out
