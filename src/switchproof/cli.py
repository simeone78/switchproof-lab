"""Bilingual CLI, without third-party runtime dependencies."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core import compare, load, record_test, save, snapshot
from .demo import fixtures
from .events import load_events, process_events, write_sanitised, apply_privacy_filter
from .report import write_report
from .public_export import project_public_events
from .dashboard import load_public_json, write_report as write_dashboard


MSG = {
    'en': {'created': 'Created', 'saved': 'Saved', 'checks': 'Checks', 'test': 'Test exit code',
           'demo': 'SYNTHETIC DEMO ONLY: not a real gateway test.', 'error': 'Error',
           'drift': 'Snapshot must match current files before running tests.',
           'note': 'Model names are requested labels; actual upstream is NOT verified.',
           'dashboard': 'Dashboard generated'},
    'it': {'created': 'Creato', 'saved': 'Salvato', 'checks': 'Controlli', 'test': 'Codice uscita test',
           'demo': 'SOLO DEMO SINTETICA: non e un test reale del gateway.', 'error': 'Errore',
           'drift': 'Il checkpoint deve coincidere con i file attuali prima del test.',
           'note': 'I modelli sono nomi richiesti; l\'upstream effettivo NON e verificato.',
           'dashboard': 'Dashboard generata'},
}


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    tool_command: list[str] = []
    if argv and argv[0] == 'test' and '--' in argv:
        boundary = argv.index('--')
        tool_command = argv[boundary + 1:]
        argv = argv[:boundary]
    parser = argparse.ArgumentParser(prog='switchproof', description='SwitchProof Lab -- bilingual AI coding continuity checks / controlli di continuità AI')
    sub = parser.add_subparsers(dest='command', required=True)

    d = sub.add_parser('demo', help='Generate synthetic HTML reports / genera report dimostrativi')
    d.add_argument('--out-dir', type=Path, default=Path('switchproof-demo'))
    d.add_argument('--lang', choices=('en', 'it'), default='en')

    s = sub.add_parser('snapshot', help='Capture project checkpoint / crea checkpoint progetto')
    s.add_argument('--root', type=Path, default=Path('.'))
    s.add_argument('--out', type=Path, required=True)
    s.add_argument('--goal', required=True)
    s.add_argument('--model', default='not-specified')
    s.add_argument('--decision', action='append', default=[])
    s.add_argument('--completed', action='append', default=[])
    s.add_argument('--pending', action='append', default=[])
    s.add_argument('--lang', choices=('en', 'it'), default='en')

    t = sub.add_parser('test', help='Run an explicit test and attach local execution evidence / esegui e registra un test')
    t.add_argument('snapshot', type=Path)
    t.add_argument('--root', type=Path, default=Path('.'))
    t.add_argument('--out', type=Path, required=True)
    t.add_argument('--name', required=True)
    t.add_argument('--verifies', action='append', default=[])
    t.add_argument('--lang', choices=('en', 'it'), default='en')

    c = sub.add_parser('compare', help='Compare checkpoints and create bilingual report / confronta checkpoint')
    c.add_argument('before', type=Path)
    c.add_argument('after', type=Path)
    c.add_argument('--out', type=Path, required=True)
    c.add_argument('--json', type=Path)
    c.add_argument('--lang', choices=('en', 'it'), default='en')

    e = sub.add_parser('events', help='Import and sanitise continuity events / importa e pulisci eventi')
    e.add_argument('--input', type=Path, required=True, help='Path to .continuity/events.jsonl')
    e.add_argument('--out', type=Path, required=True, help='Output JSON file with sanitised events')
    e.add_argument('--lang', choices=('en', 'it'), default='en')
    e.add_argument('--public', action='store_true', help='Minimised export with aliases / esportazione minima con alias')

    d = sub.add_parser('dashboard', help='Generate HTML dashboard from public events / genera dashboard HTML')
    d.add_argument('--input', type=Path, required=True, help='Path to switchproof-public-v1 JSON file')
    d.add_argument('--out', type=Path, required=True, help='Output HTML file')
    d.add_argument('--lang', choices=('en', 'it'), default='en')

    args = parser.parse_args(argv)
    lang = args.lang
    msg = MSG[lang]
    try:
        if args.command == 'demo':
            folder = args.out_dir
            folder.mkdir(parents=True, exist_ok=True)
            f = fixtures()
            for key, sample in f.items():
                save(folder / f'{key}.json', sample)
            for case in ('healthy', 'risk'):
                result = compare(f[f'{case}-before'], f[f'{case}-after'])
                write_report(folder / f'{case}.html', result, lang)
            print(msg['demo'])
            print(f'{msg["created"]}: {folder / "healthy.html"}')
            print(f'{msg["created"]}: {folder / "risk.html"}')
            return 0

        if args.command == 'snapshot':
            evidence = snapshot(root=args.root, goal=args.goal, model=args.model, decisions=args.decision,
                                completed=args.completed, pending=args.pending)
            save(args.out, evidence)
            print(f'{msg["saved"]}: {args.out} ({len(evidence["files"])} .py files)')
            print(msg['note'])
            return 0

        if args.command == 'test':
            program = tool_command
            if not program:
                raise ValueError('Expected -- COMMAND / atteso -- COMANDO')
            evidence, rc = record_test(load(args.snapshot), root=args.root, command=program,
                                       name=args.name, verifies=args.verifies)
            save(args.out, evidence)
            print(f'{msg["test"]}: {rc}. {msg["saved"]}: {args.out}')
            return 0 if rc == 0 else 1

        if args.command == 'compare':
            result = compare(load(args.before), load(args.after))
            write_report(args.out, result, lang)
            if args.json:
                args.json.parent.mkdir(parents=True, exist_ok=True)
                with args.json.open('x', encoding='utf-8') as f:
                    json.dump(result, f, ensure_ascii=False, indent=2)
                    f.write('\n')
            counts = result['summary']
            print(f'{msg["saved"]}: {args.out}')
            print(f'{msg["checks"]}: PASS={counts["pass"]}, FAIL={counts["fail"]}, REVIEW={counts["warn"]}')
            print(msg['note'])
            return 2 if counts['fail'] else (1 if counts['warn'] else 0)

        if args.command == 'events':
            events = load_events(args.input)
            if args.public:
                sanitized = project_public_events(events)
            else:
                sanitized = apply_privacy_filter(process_events(events))
            args.out.parent.mkdir(parents=True, exist_ok=True)
            if args.out.exists():
                raise FileExistsError(f"Output file already exists: {args.out}")
            write_sanitised(sanitized, args.out)
            print(f'{msg["saved"]}: {args.out} ({len(events)} events)')
            if not args.public:
                print('LOCAL ONLY: review before sharing / SOLO LOCALE: revisionare prima di condividere')
            return 0

        if args.command == 'dashboard':
            raw = load_public_json(args.input)
            write_dashboard(args.out, raw, lang)
            print(f'{msg["dashboard"]}: {args.out}')
            return 0

    except (ValueError, FileNotFoundError, FileExistsError, PermissionError, OSError, json.JSONDecodeError) as exc:
        print(f'{msg["error"]}: {exc}', file=sys.stderr)
        return 3
    return 3


if __name__ == '__main__':
    raise SystemExit(main())