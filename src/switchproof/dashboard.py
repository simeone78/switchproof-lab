"""Standalone dashboard for the closed switchproof-public-v1 projection.

The input is a projection, not evidence that can be cryptographically verified
by the viewer. No free-form input text is accepted or inserted into JavaScript.
"""
from __future__ import annotations

from collections import Counter
import html
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from typing import Any

from .public_export import KINDS, SOURCES, TOOLS

MODEL_FIELDS = ('requested_model_hint_alias', 'requested_model_alias',
                'model_alias', 'from_model_alias', 'to_model_alias')
TOOL_KINDS = frozenset({'code_tool_pre', 'code_tool_post', 'code_tool_failure'})
TEST_OUTCOMES = frozenset({'exit_zero', 'exit_nonzero', 'unknown'})
TOP_FIELDS = frozenset({'schema', 'source_chain_checked_locally',
                        'upstream_independently_verified', 'events'})
BASE_FIELDS = frozenset({'index', 'kind', 'session_alias', 'reported_upstream_alias',
                         'model_hint_source', *MODEL_FIELDS})


def _enum(value: object, allowed: frozenset[str]) -> bool:
    return isinstance(value, str) and value in allowed


def validate_public_schema(data: dict[str, Any]) -> bool:
    """Accept only the closed schema produced by the M4.6 public exporter.

    Errors describe field categories and row numbers, never arbitrary values.
    This validates shape, not the truth of claims made by the input JSON.
    """
    if not isinstance(data, dict):
        raise ValueError('Data must be an object')
    if data.get('schema') != 'switchproof-public-v1':
        raise ValueError("Schema must be 'switchproof-public-v1'")
    if not isinstance(data.get('events'), list):
        raise ValueError("'events' must be a list")
    if set(data) != TOP_FIELDS:
        raise ValueError('Unexpected or missing top-level fields')
    if data['source_chain_checked_locally'] is not True or data['upstream_independently_verified'] is not False:
        raise ValueError('Invalid projection flags')
    for i, ev in enumerate(data['events'], 1):
        if not isinstance(ev, dict):
            raise ValueError(f'Event {i} must be an object')
        if 'kind' not in ev:
            raise ValueError(f"Event {i} missing 'kind' field")
        kind = ev['kind']
        if not _enum(kind, KINDS | {'unknown'}):
            raise ValueError(f'Event {i} invalid kind')
        if type(ev.get('index')) is not int or ev['index'] != i:
            raise ValueError(f'Event {i} invalid index')
        allowed = BASE_FIELDS
        if kind in TOOL_KINDS:
            allowed = allowed | {'tool_name', 'target_in_scope', 'matched_pretool'}
        if kind == 'test_run':
            allowed = allowed | {'test_process', 'code_digest_equal'}
            if not _enum(ev.get('test_process'), TEST_OUTCOMES):
                raise ValueError(f'Event {i} invalid test outcome')
        if not set(ev) <= allowed:
            raise ValueError(f'Event {i} unexpected field')
        for field, prefix in [('session_alias', 'session'), ('reported_upstream_alias', 'upstream'),
                              *((field, 'model') for field in MODEL_FIELDS)]:
            if field in ev and (not isinstance(ev[field], str) or
                                not re.fullmatch(prefix + r'-[1-9][0-9]{0,8}', ev[field])):
                raise ValueError(f'Event {i} invalid alias')
        if 'model_hint_source' in ev and not _enum(ev['model_hint_source'], SOURCES):
            raise ValueError(f'Event {i} invalid model hint source')
        if 'tool_name' in ev and not _enum(ev['tool_name'], TOOLS | {'other'}):
            raise ValueError(f'Event {i} invalid tool category')
        for field in ('target_in_scope', 'matched_pretool', 'code_digest_equal'):
            if field in ev and type(ev[field]) is not bool:
                raise ValueError(f'Event {i} invalid boolean')
    return True


def load_public_json(path: Path) -> dict[str, Any]:
    """Reject duplicate fields, nonstandard JSON constants and malformed input."""
    def unique_pairs(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Duplicate JSON field')
            result[key] = value
        return result

    def reject_constant(value):
        raise ValueError('Invalid JSON constant')

    try:
        data = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique_pairs,
                          parse_constant=reject_constant)
    except (UnicodeError, json.JSONDecodeError, RecursionError):
        raise ValueError('Invalid JSON input') from None
    validate_public_schema(data)
    return data


def _compute_dashboard_stats(events: list[dict[str, Any]]) -> dict[str, Any]:
    sessions = {ev['session_alias'] for ev in events if 'session_alias' in ev}
    requested = {ev[field] for ev in events for field in MODEL_FIELDS if field in ev}
    upstreams = {ev['reported_upstream_alias'] for ev in events if 'reported_upstream_alias' in ev}
    tests = Counter(ev['test_process'] for ev in events if ev['kind'] == 'test_run')
    known = tests['exit_zero'] + tests['exit_nonzero']
    return {
        'events': len(events), 'sessions': len(sessions), 'requested': len(requested),
        'upstreams': len(upstreams), 'test_pass': tests['exit_zero'],
        'test_fail': tests['exit_nonzero'], 'test_unknown': tests['unknown'],
        'pass_rate': tests['exit_zero'] / known * 100 if known else None,
        'pre_switch': sum(ev['kind'] == 'hook_PreModelSwitch' for ev in events),
        'post_switch': sum(ev['kind'] == 'hook_PostModelSwitch' for ev in events),
        'matched': sum(ev.get('matched_pretool') is True for ev in events),
        'unmatched': sum(ev.get('matched_pretool') is False for ev in events),
        'digest_equal': sum(ev.get('code_digest_equal') is True for ev in events),
        'digest_different': sum(ev.get('code_digest_equal') is False for ev in events),
        'event_kinds': Counter(ev['kind'] for ev in events),
    }


def _h(value: object) -> str:
    return html.escape(str(value), quote=True)


def render_html(public_data: dict[str, Any], lang: str = 'en', *, synthetic: bool = False) -> str:
    """Render a validated projection, with no network or data-bearing scripts.

    Only the bundled synthetic generator sets synthetic=True. It is an explicit
    presentation label, never a proof of where the data came from.
    """
    if lang not in ('en', 'it'):
        raise ValueError('Language must be en or it')
    validate_public_schema(public_data)
    events = public_data['events']
    stats = _compute_dashboard_stats(events)

    def t(en: str, it: str, tag: str = 'span') -> str:
        return f'<{tag} data-en="{_h(en)}" data-it="{_h(it)}">{_h(en if lang == "en" else it)}</{tag}>'

    def metric(value: object, en: str, it: str) -> str:
        return f'<div class="metric"><strong>{_h(value)}</strong>{t(en,it)}</div>'

    rate = '—' if stats['pass_rate'] is None else f"{stats['pass_rate']:.1f}%"
    metrics = ''.join([
        metric(stats['events'], 'Events processed', 'Eventi elaborati'),
        metric(stats['sessions'], 'Session aliases', 'Alias di sessione'),
        metric(stats['requested'], 'Requested model aliases', 'Alias dei modelli richiesti'),
        metric(stats['upstreams'], 'Reported upstream aliases', 'Alias upstream riportati'),
        metric(rate, 'Test process success rate', 'Tasso di successo dei processi di test'),
    ])
    switches = [ev for ev in events if ev['kind'] in ('hook_PreModelSwitch', 'hook_PostModelSwitch')]
    marks = []
    switch_rows = []
    for ev in switches:
        x = 70 + 650 * (ev['index'] - 1) / max(1, len(events) - 1)
        pre = ev['kind'] == 'hook_PreModelSwitch'
        y = 44 if pre else 88
        marks.append(f'<circle cx="{x:.2f}" cy="{y}" r="5" class="{"pre" if pre else "post"}"><title>#{ev["index"]} · {_h(ev["kind"])}</title></circle>')
        switch_rows.append(f'<tr><td>{ev["index"]}</td><td>{t("Before", "Prima") if pre else t("After", "Dopo")}</td><td>{_h(ev.get("session_alias", "—"))}</td><td>{_h(ev.get("from_model_alias", "—"))}</td><td>{_h(ev.get("to_model_alias", "—"))}</td><td>{_h(ev.get("reported_upstream_alias", "—"))}</td></tr>')
    timeline = f'''<svg viewBox="0 0 760 118" role="img" aria-label="Event index / Indice evento">
    <path d="M70 44H720 M70 88H720" class="axis"/><text x="8" y="48">PRE</text><text x="8" y="92">POST</text>
    {''.join(marks)}<text x="70" y="113">{1 if events else 0}</text><text x="720" y="113" text-anchor="end">{len(events)}</text></svg>'''
    distribution = ''.join(f'<div class="barrow"><code>{_h(kind)}</code><div class="bartrack"><span style="width:{count / max(1, len(events))*100:.3f}%"></span></div><b>{count}</b></div>' for kind,count in sorted(stats['event_kinds'].items()))
    checks = ''.join([
        metric(stats['test_pass'], 'Test processes: exit 0', 'Processi di test: exit 0'),
        metric(stats['test_fail'], 'Test processes: nonzero exit', 'Processi di test: exit non zero'),
        metric(stats['test_unknown'], 'Unknown test outcomes', 'Esiti test sconosciuti'),
        metric(stats['matched'], 'Matched pre-tool events', 'Eventi pre-tool associati'),
        metric(stats['unmatched'], 'Explicitly unmatched pre-tool events', 'Eventi pre-tool esplicitamente non associati'),
        metric(stats['digest_equal'], 'Equal before/after code digests', 'Digest codice prima/dopo uguali'),
        metric(stats['digest_different'], 'Different before/after code digests', 'Digest codice prima/dopo diversi'),
    ])
    headers = [('Index','Indice'),('Kind','Tipo'),('Session','Sessione'),('Requested / hint','Richiesto / indicazione'),('From → to','Da → a'),('Reported upstream','Upstream riportato'),('Tool','Strumento'),('Outcome','Esito'),('Hint source','Fonte indicazione'),('Scope / matched / digest equal','Ambito / associato / digest uguale')]
    rows = []
    for ev in events:
        requested = ' / '.join(dict.fromkeys(ev[f] for f in MODEL_FIELDS[:3] if f in ev)) or '—'
        transition = (' → '.join(ev.get(f, '—') for f in MODEL_FIELDS[3:]) if any(f in ev for f in MODEL_FIELDS[3:]) else '—')
        outcome = ev.get('test_process', '')
        tri = ' / '.join(str(ev[f]).lower() if f in ev else '—' for f in ('target_in_scope','matched_pretool','code_digest_equal'))
        cells = [str(ev['index']),ev['kind'],ev.get('session_alias','—'),requested,transition,ev.get('reported_upstream_alias','—'),ev.get('tool_name','—'),outcome or '—',ev.get('model_hint_source','—'),tri]
        rows.append(f'<tr data-kind="{_h(ev["kind"])}" data-status="{_h(outcome)}">'+''.join(f'<td>{_h(c)}</td>' for c in cells)+'</tr>')
    kind_options = ''.join(f'<option value="{_h(k)}">{_h(k)}</option>' for k in sorted(stats['event_kinds']))
    label = t('Synthetic demonstration dashboard · illustrative data', 'Dashboard dimostrativa sintetica · dati illustrativi') if synthetic else t('Local report · review before sharing', 'Report locale · revisionare prima di condividere')
    title = 'SwitchProof Lab · Dashboard'
    return f'''<!doctype html>
<html lang="{lang}" data-theme="dark"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>{title}</title><style>{CSS}</style></head><body><main>
<header><div class="brand"><div class="mark" aria-hidden="true">SP</div><div><b>SwitchProof Lab</b><small>AI Coding Continuity Observatory · v0.3.0</small></div></div><div class="controls"><div role="group" aria-label="Language / Lingua"><button id="en" onclick="setLanguage('en')" aria-pressed="{str(lang=='en').lower()}">EN</button><button id="it" onclick="setLanguage('it')" aria-pressed="{str(lang=='it').lower()}">IT</button></div><button id="theme" aria-pressed="false">{t('Light mode','Tema chiaro')}</button></div></header>
<div class="hero"><div class="eyebrow">{label}</div><h1>{t('Visual continuity analysis','Analisi visiva di continuità')}</h1><p>{t('Explore event sequences, requested models and reported outcomes.','Esplora la sequenza degli eventi, i modelli richiesti e gli esiti riportati.')}</p></div>
<div class="notice">{t('Input declares that the source chain was checked locally. This dashboard does not reverify the original chain, authenticity, completeness or upstream identity. Aliases are per export; review even minimised data before sharing.','L’input dichiara che la catena sorgente è stata controllata localmente. La dashboard non riverifica la catena originale, autenticità, completezza o identità upstream. Gli alias valgono per la singola esportazione; revisionare anche i dati minimizzati prima della condivisione.')}</div>
<section><h2>{t('Session Statistics','Statistiche delle Sessioni')}</h2><div class="metrics">{metrics}</div></section>
<section><h2>{t('Model Switch Timeline','Timeline dei Cambi di Modello')}</h2><p>{t('Markers are pre/post hook events, not verified or paired switches. Horizontal axis: event index.','I marcatori sono eventi hook pre/post, non cambi verificati o abbinati. Asse orizzontale: indice evento.')}</p><div class="legend">{t('PRE hooks','Hook PRE')}: {stats['pre_switch']} · {t('POST hooks','Hook POST')}: {stats['post_switch']}</div>{timeline}<div class="tablewrap"><table><thead><tr>{''.join('<th>'+t(*x)+'</th>' for x in [('Index','Indice'),('Hook phase','Fase hook'),('Session','Sessione'),('From','Da'),('To','A'),('Reported upstream','Upstream riportato')])}</tr></thead><tbody>{''.join(switch_rows) or '<tr><td colspan="6">'+t('No switch hooks recorded','Nessun hook di cambio registrato')+'</td></tr>'}</tbody></table></div></section>
<section><h2>{t('Event Distribution','Distribuzione degli Eventi')}</h2>{distribution or t('No events','Nessun evento')}</section>
<section><h2>{t('Test Execution Results and Continuity Indicators','Esiti dell’esecuzione dei test e Indicatori di Continuità')}</h2><div class="metrics">{checks}</div><p>{t('Success rate = exit-zero processes divided by known outcomes (exit zero + nonzero). No known outcomes: not available. Unknowns are counted separately. Equal digests and matched tool events are observations, not proof of correctness or a continuity score.','Tasso di successo = processi con exit zero divisi per esiti noti (zero + non zero). Senza esiti noti: non disponibile. Gli sconosciuti sono contati a parte. Digest uguali ed eventi tool associati sono osservazioni, non prove di correttezza né un punteggio di continuità.')}</p></section>
<section><h2>{t('Evidence Explorer','Esploratore di Evidenze')}</h2><div class="filters"><label for="search-box">{t('Search','Cerca')}<input id="search-box" type="search" autocomplete="off"></label><label for="kind-filter">{t('Event kind','Tipo evento')}<select id="kind-filter"><option value="" data-en="All kinds" data-it="Tutti i tipi">{'All kinds' if lang=='en' else 'Tutti i tipi'}</option>{kind_options}</select></label><label for="status-filter">{t('Test outcome','Esito test')}<select id="status-filter"><option value="" data-en="All outcomes" data-it="Tutti gli esiti">{'All outcomes' if lang=='en' else 'Tutti gli esiti'}</option><option value="exit_zero">exit_zero</option><option value="exit_nonzero">exit_nonzero</option><option value="unknown">unknown</option><option value="none" data-en="Not a test" data-it="Non è un test">{'Not a test' if lang=='en' else 'Non è un test'}</option></select></label><label for="page-size">{t('Rows per page','Righe per pagina')}<select id="page-size"><option>25</option><option>50</option><option>100</option></select></label></div><div class="tablewrap"><table id="evidence"><thead><tr>{''.join('<th>'+t(*x)+'</th>' for x in headers)}</tr></thead><tbody>{''.join(rows)}</tbody></table></div><p id="empty" hidden>{t('No matching events','Nessun evento corrispondente')}</p><div class="pager"><button id="prev">{t('Previous','Indietro')}</button><span id="page-info" aria-live="polite"></span><button id="next">{t('Next','Avanti')}</button></div><noscript>{t('JavaScript disabled: all event rows are shown.','JavaScript disabilitato: tutte le righe sono visibili.')}</noscript></section>
<footer>{t('Offline · No external assets · No telemetry','Offline · Nessuna risorsa esterna · Nessuna telemetria')} · SwitchProof Lab</footer></main><script>{SCRIPT}</script></body></html>'''


def write_report(path: Path, public_data: dict[str, Any], lang: str = 'en', *, overwrite: bool = False, synthetic: bool = False) -> None:
    """Validate before creating output; exclusive by default, atomic replace if requested."""
    content = render_html(public_data, lang, synthetic=synthetic)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not overwrite:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            try:
                stream.write(content)
                stream.flush()
            except BaseException:
                path.unlink(missing_ok=True)
                raise
        return
    temp = None
    try:
        with NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as stream:
            temp = Path(stream.name)
            stream.write(content)
        os.replace(temp, path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


CSS = '''
:root{color-scheme:dark;--bg:#0b1220;--surface:#121e30;--panel:#192a40;--muted:#a8b8ce;--line:#34465e;--teal:#5eead4;--amber:#fbbf77;--white:#edf4ff;--focus:#7dd3fc}
:root[data-theme="light"]{color-scheme:light;--bg:#f4f7fb;--surface:#fff;--panel:#e7edf5;--muted:#44556d;--line:#c8d3e2;--teal:#0a7068;--amber:#995410;--white:#172539;--focus:#0369a1}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--white);font:15px/1.55 system-ui,sans-serif}main{max-width:1280px;margin:auto;padding:24px}header,.brand,.controls,.pager{display:flex;align-items:center;gap:12px;flex-wrap:wrap}header{justify-content:space-between;border-bottom:1px solid var(--line);padding-bottom:18px}.brand small{display:block;color:var(--muted)}.mark{display:grid;place-items:center;border:1px solid var(--teal);color:var(--teal);width:46px;height:46px;border-radius:12px;font-weight:800}button,input,select{font:inherit;color:var(--white);background:var(--surface);border:1px solid var(--line);padding:8px 11px;border-radius:8px}button{cursor:pointer}button[aria-pressed=true]{border-color:var(--teal);color:var(--teal)}button:disabled{opacity:.5;cursor:default}:focus-visible{outline:2px solid var(--focus);outline-offset:2px}.hero{padding:32px 0 12px}.eyebrow{font-size:12px;text-transform:uppercase;letter-spacing:.08em;color:var(--teal);font-weight:700}h1{font-size:clamp(30px,5vw,46px);letter-spacing:-.04em;margin:8px 0}h2{font-size:20px;margin:0 0 16px}p,footer{color:var(--muted)}.notice{border-left:3px solid var(--amber);background:var(--surface);padding:14px 18px;font-size:13px}section{margin:20px 0;background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:20px}.metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px}.metric{border:1px solid var(--line);background:var(--panel);border-radius:10px;padding:15px}.metric strong{display:block;font-size:28px;color:var(--teal);font-variant-numeric:tabular-nums}.metric span{color:var(--muted);font-size:13px}svg{width:100%;height:auto;max-height:160px}svg text{fill:var(--muted);font:12px system-ui}.axis{stroke:var(--line);fill:none}.pre{fill:var(--amber)}.post{fill:var(--teal)}.legend{font-size:13px;color:var(--muted)}.tablewrap{overflow:auto}table{width:100%;border-collapse:collapse;font-size:13px;text-align:left}th,td{padding:9px 10px;border-bottom:1px solid var(--line);vertical-align:top}th{background:var(--panel);white-space:nowrap}td{overflow-wrap:anywhere;min-width:55px}.barrow{display:grid;grid-template-columns:minmax(155px,1fr) 2fr 45px;gap:12px;align-items:center;margin:8px 0}.bartrack{height:10px;background:var(--panel);border-radius:6px;overflow:hidden}.bartrack span{display:block;background:var(--teal);height:100%}.filters{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:16px}.filters label{display:flex;flex-direction:column;gap:5px;color:var(--muted);font-size:13px}.pager{justify-content:flex-end;margin-top:16px}.pager span{font-variant-numeric:tabular-nums}[hidden]{display:none!important}footer{font-size:12px;padding:10px 0 30px}@media(max-width:750px){main{padding:12px}section{padding:14px}.metrics{grid-template-columns:repeat(auto-fit,minmax(130px,1fr))}.barrow{grid-template-columns:minmax(115px,1fr) 1fr 32px;gap:6px}.barrow code{font-size:11px;overflow-wrap:anywhere}.filters label{max-width:100%}input,select{max-width:100%}}
'''

SCRIPT = '''
'use strict';
const byId=id=>document.getElementById(id);
const rows=Array.from(document.querySelectorAll('#evidence tbody tr'));
let language=document.documentElement.lang;
let page=0;
function setLanguage(lang){
  if(lang!=='en' && lang!=='it')return;
  language=lang; document.documentElement.lang=lang;
  document.querySelectorAll('[data-en][data-it]').forEach(el=>{el.textContent=el.getAttribute('data-'+lang);});
  ['en','it'].forEach(x=>byId(x).setAttribute('aria-pressed',String(x===lang)));
  updateTheme(); updateRows();
}
function updateTheme(){
  const light=document.documentElement.dataset.theme==='light';
  byId('theme').setAttribute('aria-pressed',String(light));
  byId('theme').querySelector('span').textContent=light?(language==='it'?'Tema scuro':'Dark mode'):(language==='it'?'Tema chiaro':'Light mode');
}
byId('theme').addEventListener('click',()=>{document.documentElement.dataset.theme=document.documentElement.dataset.theme==='light'?'dark':'light';updateTheme();});
function updateRows(){
  const q=byId('search-box').value.toLowerCase();
  const kind=byId('kind-filter').value, status=byId('status-filter').value;
  const size=Number(byId('page-size').value);
  const filtered=rows.filter(row=>(!kind||row.dataset.kind===kind)&&(!status||(status==='none'?!row.dataset.status:row.dataset.status===status))&&row.textContent.toLowerCase().includes(q));
  const pages=Math.max(1,Math.ceil(filtered.length/size));
  page=Math.max(0,Math.min(page,pages-1));
  const visible=new Set(filtered.slice(page*size,(page+1)*size));
  rows.forEach(row=>{row.hidden=!visible.has(row);});
  byId('empty').hidden=filtered.length!==0;
  byId('prev').disabled=page===0; byId('next').disabled=page>=pages-1;
  byId('page-info').textContent=(language==='it'?'Pagina ':'Page ')+(page+1)+' / '+pages+' · '+filtered.length+(language==='it'?' eventi':' events');
}
['search-box','kind-filter','status-filter','page-size'].forEach(id=>byId(id).addEventListener(id==='search-box'?'input':'change',()=>{page=0;updateRows();}));
byId('prev').addEventListener('click',()=>{page--;updateRows();});
byId('next').addEventListener('click',()=>{page++;updateRows();});
setLanguage(language);
'''
