"""Portable bilingual HTML report: inline CSS/JS, no remote assets."""
from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any


def h(s: object) -> str:
    return html.escape(str(s), quote=True)


def bi(en: str, it: str, *, tag: str = 'span', cls: str = '') -> str:
    name = f' class="{h(cls)}"' if cls else ''
    return f'<{tag}{name} data-en="{h(en)}" data-it="{h(it)}">{h(en)}</{tag}>'


TITLES = {
    'goal': ('Goal preserved', 'Obiettivo preservato'),
    'decisions': ('Decisions retained', 'Decisioni conservate'),
    'completed': ('Completed work retained', 'Attività completate conservate'),
    'pending': ('Pending work accounted for', 'Attività pendenti tracciate'),
    'claims': ('New completion claims supported', 'Nuove attività completate con evidenze'),
    'code': ('Source changes covered by fresh tests', 'Modifiche al codice coperte da test aggiornati'),
}
DESCRIPTIONS = {
    'goal': ('Before and after checkpoints must agree on the objective.', 'I checkpoint prima e dopo devono concordare sull’obiettivo.'),
    'decisions': ('Existing technical decisions must not silently disappear.', 'Le decisioni tecniche esistenti non devono scomparire senza spiegazione.'),
    'completed': ('Previously completed tasks must not be lost.', 'Le attività già completate non devono andare perse.'),
    'pending': ('Previously pending tasks must remain pending or become completed.', 'Le attività pendenti devono restare pendenti oppure risultare completate.'),
    'claims': ('Newly completed tasks need an explicitly captured passing test linked to that task and current file hashes.', 'Le nuove attività completate richiedono un test realmente eseguito, con esito positivo, associato al task e agli hash attuali.'),
    'code': ('Code changes require a captured passing test for the current source hashes. A changed file is not inherently an error.', 'Le modifiche al codice richiedono un test registrato con esito positivo e hash correnti. Modificare un file non è di per sé un errore.'),
}
STATUS = {'pass': ('PASS', 'SUPERATO'), 'fail': ('FAIL', 'NON SUPERATO'), 'warn': ('REVIEW', 'DA VERIFICARE')}


def render_html(result: dict[str, Any], lang: str = 'en') -> str:
    if lang not in ('en', 'it'):
        raise ValueError('Language must be en or it')
    counts = result['summary']
    synthetic = result['mode'] == 'synthetic'
    overall = 'fail' if counts['fail'] else ('warn' if counts['warn'] else 'pass')
    badge = bi('SYNTHETIC DEMO · NOT A REAL MODEL SWITCH', 'DEMO SINTETICA · NON È UN VERO CAMBIO MODELLO') if synthetic else bi('LOCAL SNAPSHOTS · UPSTREAM NOT VERIFIED', 'CHECKPOINT LOCALI · UPSTREAM NON VERIFICATO')
    cards = []
    for check in result['checks']:
        key = check['id']
        items = check['items']
        examples = ''.join(f'<li><code>{h(item)}</code></li>' for item in items[:25])
        if len(items) > 25:
            examples += f'<li>+{len(items)-25} more / altri</li>'
        cards.append(f'''<article class="check">
          <div class="check-top"><div class="check-symbol {h(check['status'])}">{'✓' if check['status']=='pass' else '!'}</div>
          <div class="check-main"><h3>{bi(*TITLES[key])}</h3><p>{bi(*DESCRIPTIONS[key])}</p></div>
          <span class="status {h(check['status'])}">{bi(*STATUS[check['status']])}</span></div>
          {f'<ul class="issues">{examples}</ul>' if examples else ''}
        </article>''')
    changed = result['changed_files']
    files_markup = ''.join(f'<li><code>{h(f)}</code></li>' for f in changed[:30]) or '<li class="muted">—</li>'
    if len(changed) > 30:
        files_markup += f'<li>+{len(changed)-30} more / altri</li>'
    return f'''<!doctype html>
<html lang="{h(lang)}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>SwitchProof Lab · {h(result['requested_before'])} → {h(result['requested_after'])}</title>
<style>
:root{{--bg:#080d19;--surface:#111b2e;--panel:#16233a;--muted:#9badc6;--line:#2b3950;--teal:#50e2c2;--amber:#ffc16b;--red:#ff8e98;--white:#f4f7fc}}
*{{box-sizing:border-box}}html{{scroll-behavior:smooth}}body{{margin:0;background:radial-gradient(circle at 85% 8%,#153f4c 0,transparent 29%),radial-gradient(circle at 7% 13%,#18284a 0,transparent 34%),var(--bg);color:var(--white);font:15px/1.6 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}}
main{{max-width:1150px;margin:0 auto;padding:28px 24px 72px}}.top{{display:flex;align-items:center;justify-content:space-between;gap:16px;border-bottom:1px solid var(--line);padding-bottom:20px}}.logo{{display:flex;align-items:center;gap:12px;font-size:18px;font-weight:800;letter-spacing:-.5px}}.mark{{display:grid;place-items:center;height:35px;width:35px;border-radius:11px;background:#143a44;color:var(--teal);font-size:23px}}
.toggle{{display:flex;border:1px solid var(--line);border-radius:10px;padding:3px;background:#0c1524}}.toggle button{{cursor:pointer;background:transparent;border:0;border-radius:7px;color:var(--muted);padding:7px 13px;font-weight:700}}.toggle button.active{{background:#2a4650;color:var(--white)}}.eyebrow{{color:var(--teal);font-weight:700;letter-spacing:.13em;text-transform:uppercase;font-size:11px;margin-top:45px}}h1{{font-size:clamp(32px,5vw,56px);max-width:800px;letter-spacing:-.055em;line-height:1.05;margin:12px 0 17px}}.lede{{color:var(--muted);font-size:16px;max-width:750px;margin:0 0 25px}}.chip{{display:inline-block;border:1px solid #42627a;background:#142b3c;border-radius:50px;color:#b4dbe5;padding:6px 13px;font-size:11px;font-weight:750;letter-spacing:.04em}}.score{{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin:34px 0 32px}}.metric{{border:1px solid var(--line);border-radius:15px;background:linear-gradient(140deg,#18263e,#101a2c);padding:20px}}.metric .value{{font-size:33px;font-weight:850;letter-spacing:-.04em;line-height:1.2}}.metric .label{{color:var(--muted);margin-top:9px;font-size:13px}}.mint{{color:var(--teal)}}.warncolor{{color:var(--amber)}}.redcolor{{color:var(--red)}}.section-head{{display:flex;align-items:center;justify-content:space-between;gap:14px;margin:36px 0 13px}}h2{{font-size:21px;margin:0;letter-spacing:-.025em}}.route{{display:grid;grid-template-columns:1fr 54px 1fr;align-items:center;gap:10px;border:1px solid var(--line);border-radius:16px;background:#10192b;padding:20px}}.model{{background:#172640;padding:17px;border-radius:11px;overflow-wrap:anywhere}}.model small{{display:block;text-transform:uppercase;color:var(--muted);letter-spacing:.08em;margin-bottom:5px;font-size:10px}}.model strong{{font-size:17px}}.arrow{{font-size:29px;color:var(--teal);text-align:center}}.checks{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}}.check{{background:var(--surface);border:1px solid var(--line);border-radius:15px;padding:19px}}.check-top{{display:flex;gap:12px;align-items:flex-start}}.check-symbol{{height:29px;width:29px;display:grid;place-items:center;flex:0 0 29px;border-radius:9px;font-weight:900}}.check-symbol.pass{{background:#143f38;color:var(--teal)}}.check-symbol.fail{{background:#48232d;color:var(--red)}}.check-symbol.warn{{background:#493421;color:var(--amber)}}.check-main{{flex:1}}h3{{margin:0;font-size:15px}}.check p{{margin:4px 0 0;color:var(--muted);font-size:12.5px;line-height:1.55}}.status{{font-size:10px;font-weight:800;white-space:nowrap;letter-spacing:.04em}}.status.pass{{color:var(--teal)}}.status.fail{{color:var(--red)}}.status.warn{{color:var(--amber)}}.issues{{margin:12px 0 0 40px;padding:0;color:var(--amber)}}code{{background:#25334b;color:#d4e6fb;padding:2px 6px;border-radius:5px;overflow-wrap:anywhere}}.files{{background:var(--surface);border:1px solid var(--line);border-radius:15px;padding:18px 24px}}.files ul{{padding-left:17px;columns:2}}.files li{{margin:6px 0}}.foot{{border-top:1px solid var(--line);padding-top:22px;color:var(--muted);font-size:12px;margin-top:37px}}.muted{{color:var(--muted)}}
@media(max-width:750px){{.score{{grid-template-columns:repeat(2,1fr)}}.checks{{grid-template-columns:1fr}}.route{{grid-template-columns:1fr}}.arrow{{transform:rotate(90deg)}}.files ul{{columns:1}}.check-top{{flex-wrap:wrap}}}}
</style></head><body><main>
<header class="top"><div class="logo"><span class="mark">↗</span> SwitchProof <span style="color:var(--teal)">Lab</span></div><div class="toggle" role="group" aria-label="Language / Lingua"><button id="en" onclick="setLanguage('en')">EN</button><button id="it" onclick="setLanguage('it')">IT</button></div></header>
<p class="eyebrow">{bi('AI CODING CONTINUITY / EVIDENCE REPORT','CONTINUITÀ SVILUPPO AI / REPORT EVIDENZE')}</p>
<h1>{bi('Did the next model keep the plot?', 'Il modello successivo ha mantenuto il contesto?')}</h1>
<p class="lede">{bi('A structured comparison of two coding checkpoints. Claims, code changes and recorded tests are kept separate.', 'Confronto strutturato di due checkpoint di sviluppo. Dichiarazioni, modifiche e test registrati restano distinti.')}</p>
<span class="chip">{badge}</span>
<div class="score"><div class="metric"><div class="value mint">{counts['pass']}</div><div class="label">{bi('Checks passed','Controlli superati')}</div></div>
<div class="metric"><div class="value redcolor">{counts['fail']}</div><div class="label">{bi('Checks failed','Controlli non superati')}</div></div>
<div class="metric"><div class="value warncolor">{counts['warn']}</div><div class="label">{bi('Needs review','Da verificare')}</div></div>
<div class="metric"><div class="value">{len(changed)}</div><div class="label">{bi('Source files changed','File sorgente modificati')}</div></div></div>
<div class="section-head"><h2>{bi('The handoff','Il passaggio di consegne')}</h2></div>
<div class="route"><div class="model"><small>{bi('BEFORE · REQUESTED MODEL', 'PRIMA · MODELLO RICHIESTO')}</small><strong>{h(result['requested_before'])}</strong></div><div class="arrow">→</div><div class="model"><small>{bi('AFTER · REQUESTED MODEL', 'DOPO · MODELLO RICHIESTO')}</small><strong>{h(result['requested_after'])}</strong></div></div>
<p class="muted" style="font-size:12px">{bi('Requested model names do not prove which upstream actually executed a request.', 'I nomi dei modelli richiesti non provano quale upstream abbia realmente eseguito la richiesta.')}</p>
<div class="section-head"><h2>{bi('Continuity checks', 'Controlli di continuità')}</h2><span class="muted">{len(result['checks'])} {bi('checks','controlli')}</span></div>
<div class="checks">{''.join(cards)}</div>
<div class="section-head"><h2>{bi('Changed source files', 'File sorgente modificati')}</h2></div>
<div class="files"><ul>{files_markup}</ul></div>
<div class="foot">{bi('Privacy: this report contains checkpoint metadata and file names, not source contents or API keys. Do not publish reports from private repositories without review. JSON records are not signed attestations; passing checks do not guarantee complete software correctness.', 'Privacy: questo report contiene metadati dei checkpoint e nomi dei file, non il contenuto del codice né chiavi API. Non pubblicare report di repository privati senza revisione. I JSON non sono attestazioni firmate; superare i controlli non garantisce la correttezza completa del software.')}<p>SwitchProof Lab · v0.3.0 · {h(result['created_at'])}</p></div>
</main><script>
function setLanguage(lang){{document.documentElement.lang=lang;document.querySelectorAll('[data-en]').forEach(el=>{{el.textContent=el.getAttribute('data-'+lang)}});for(const x of ['en','it']){{const b=document.getElementById(x);b.classList.toggle('active',x===lang);b.setAttribute('aria-pressed',String(x===lang))}}}}
setLanguage({json.dumps(lang)});
</script></body></html>'''


def write_report(path: Path, result: dict[str, Any], lang: str = 'en', *, overwrite: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    content = render_html(result, lang)
    with path.open('w' if overwrite else 'x', encoding='utf-8') as f:
        f.write(content)
