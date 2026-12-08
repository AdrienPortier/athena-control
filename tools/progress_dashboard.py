"""Page de suivi locale.  python tools/progress_dashboard.py [--port 8765] [--dir state/progress]
Ouvre http://localhost:8765 ; la page se rafraîchit toutes les 2 s."""
import argparse
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from hoi.progress import load_all, stale  # noqa: E402

PAGE = """<!doctype html><html lang="fr"><meta charset="utf-8"><title>Suivi des exécutions</title>
<style>
body{font-family:system-ui,sans-serif;margin:24px;background:#fafafa;color:#222}
.run{background:#fff;border:1px solid #ddd;border-radius:8px;padding:14px 18px;margin-bottom:14px}
h2{margin:0 0 4px;font-size:17px}.sub{color:#666;font-size:13px;margin-bottom:8px}
.bar{height:14px;background:#e8e8e8;border-radius:7px;overflow:hidden}.bar>div{height:100%;background:#2a78c8}
.done .bar>div{background:#2e8b57}.failed .bar>div,.dead .bar>div{background:#c0392b}
.k{display:grid;grid-template-columns:150px 1fr;gap:2px 10px;font-size:14px;margin-top:8px}.k b{color:#555;font-weight:600}
.alert{color:#c0392b;font-size:13px}.kind{font-size:12px;padding:2px 9px;border-radius:9px;margin-left:8px;font-weight:600;color:#fff}.k-athena{background:#2a78c8}.k-hoi4{background:#c0580f}.k-bench{background:#6b6b6b}.k-analyse{background:#7a4fa3}.k-mixte{background:#1b8a6b}.k-tests{background:#b8860b}
.tag{font-size:12px;padding:1px 8px;border-radius:9px;background:#eef;margin-left:8px}
</style><body><h1 style="font-size:20px">Suivi des exécutions</h1><div id="r">Chargement…</div>
<script>
const f=s=>{if(s==null)return'?';s=Math.round(s);const h=Math.floor(s/3600),m=Math.floor(s%3600/60),x=s%60;
return h?`${h} h ${String(m).padStart(2,'0')} min`:m?`${m} min ${String(x).padStart(2,'0')} s`:`${x} s`};
async function go(){try{const d=await (await fetch('/api')).json();
document.getElementById('r').innerHTML=d.length?d.map(r=>{
const e=r.eta||{},pct=(100*r.global_fraction).toFixed(1),cls=r.dead?'dead':r.status;
const clock=r.eta_clock?r.eta_clock.slice(11,16):'?';
const res=Object.entries(r.results||{}).map(([k,v])=>`${k} = ${typeof v==='number'?v.toFixed(3):v}`).join(' · ');
const hoi=(r.kind==='hoi4'||r.kind==='mixte');const g=r.game?`<b>${hoi?'Date de jeu HOI4':'Date simulée (moteur)'}</b><span>${r.game.current} → ${r.game.end}${hoi?' · instance HOI4 '+(r.game.instance_alive?'vivante':'<span class=alert>ARRÊTÉE</span>'):''}</span>`:'';
const idle=(r.status==='running'&&r.idle_s>120)?`<div class=alert>Aucun progrès depuis ${f(r.idle_s)}</div>`:'';
return `<div class="run ${cls}"><h2>${r.title}<span class='kind k-${r.kind||'athena'}'>${r.kind_label||'non précisé'}</span><span class=tag>${r.dead?'MORT ?':r.status}</span></h2>
<div class=sub>${r.detail?r.detail+' · ':''}${r.run_id} · démarré ${r.started.slice(0,16).replace('T',' ')}</div>
<div class=bar><div style="width:${pct}%"></div></div>
<div class=k><b>Avancement</b><span>${pct} % <small style='color:#888'>(${r.bar_basis||''})</small></span>
<b>Étape</b><span>${r.stage||'-'} (${r.stage_done}/${r.stage_total} ${r.unit})</span>
<b>Temps</b><span>écoulé ${f(r.elapsed_s)} · restant ≈ ${f(e.mean_s)} (${f(e.low_s)} à ${f(e.high_s)}) · fin vers ${clock}</span>
<b>Base de l'estimation</b><span>${e.basis||''}</span>${g}
${res?`<b>Résultats provisoires</b><span>${res}</span>`:''}
${r.note?`<b>Dernière action</b><span>${r.note}</span>`:''}</div>${idle}
${(r.alerts||[]).slice(-3).map(a=>`<div class=alert>${a.level}: ${a.message}</div>`).join('')}</div>`}).join(''):'Aucune exécution suivie.';
}catch(x){document.getElementById('r').textContent='Serveur injoignable'}}
go();setInterval(go,2000);
</script></body></html>"""


def make_handler(state_dir):
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.startswith("/api"):
                recs = load_all(state_dir)
                for r in recs:
                    r["dead"] = stale(r)
                body, ctype = json.dumps(recs).encode(), "application/json"
            else:
                body, ctype = PAGE.encode(), "text/html; charset=utf-8"
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
    return H


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--dir", default=None)
    a = ap.parse_args()
    print(f"http://localhost:{a.port}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", a.port), make_handler(a.dir)).serve_forever()


if __name__ == "__main__":
    main()
