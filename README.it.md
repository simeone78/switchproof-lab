# SwitchProof Lab

**Cambia modello. Preserva la continuità. Verifica le evidenze.**

[English](README.md) | [Italiano](README.it.md)

SwitchProof Lab è una **CLI bilingue, eseguibile interamente in locale**, per confrontare checkpoint di sviluppo software assistito da AI. Segnala obiettivi persi, decisioni dimenticate, task dichiarati completati senza prove e modifiche al codice prive di test aggiornati. Produce un report HTML autonomo con selettore **EN / IT**.

> **Stato: candidata alpha v0.3.0, non un benchmark completo né un sistema di attestazione.** Le demo offline sono esplicitamente sintetiche. Nei checkpoint è indicato il modello *richiesto*, non necessariamente l'upstream che ha risposto. Per la demo non servono modelli AI né API key.

## Avvio rapido — senza installazione

Richiede Python 3.10+; nessuna dipendenza runtime esterna.

```bash
PYTHONPATH=src python3 -m switchproof demo --out-dir local-reports --lang it
```

Apri `local-reports/healthy.html` (esempio positivo) oppure `local-reports/risk.html` (esempio con anomalie). Entrambe le pagine consentono il cambio lingua EN/IT in qualsiasi momento. Vengono prodotti soltanto file JSON/HTML sintetici.

Per utilizzare il comando `switchproof`, installa il progetto in un ambiente virtuale:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/switchproof demo --out-dir local-reports --lang it
```

## Utilizzo reale: checkpoint / test / confronto

Esegui i comandi dalla directory **del progetto da esaminare**, con `switchproof` già installato. Conserva le evidenze private in `local-reports/`.

**Prima del cambio modello:**

```bash
switchproof snapshot --root . --out local-reports/before.json \
  --goal "Implementare una funzione di normalizzazione" \
  --model "modello-A" --decision "Solo libreria standard" --pending implementation
```

Fai lavorare l'agente. **Dopo il cambio modello:**

```bash
switchproof snapshot --root . --out local-reports/after.json \
  --goal "Implementare una funzione di normalizzazione" \
  --model "modello-B" --decision "Solo libreria standard" --completed implementation
```

**Esegui un test scelto da te**, collegandolo agli hash e al task:

```bash
switchproof test local-reports/after.json --root . \
  --out local-reports/after-tested.json --name unit-tests --verifies implementation \
  -- python3 -m unittest discover -s tests
```

**Confronta e crea il report bilingue:**

```bash
switchproof compare local-reports/before.json local-reports/after-tested.json \
  --out local-reports/continuity.html --json local-reports/result.json --lang it
```

Codici di uscita: `0` se tutti i controlli passano, `1` se ci sono solo avvisi, `2` se un controllo fallisce, `3` per input non valido o errore operativo.

## Regole di confronto dei checkpoint

| Controllo | Significato |
|---|---|
| Obiettivo preservato | L'obiettivo rimane identico |
| Decisioni conservate | Le decisioni già prese non scompaiono |
| Attività completate conservate | Nessun task completato viene perso |
| Attività pendenti tracciate | Restano pendenti oppure diventano completate |
| Completamento supportato da evidenze | I nuovi task completati hanno un test locale con esito positivo associato al task e agli hash attuali |
| Modifiche verificate | I file Python modificati hanno un test positivo riferito agli hash correnti; altrimenti viene segnalato un avviso |

Un test superato **non garantisce** la correttezza completa di tutti i requisiti. I file JSON locali non sono attestazioni firmate e possono essere modificati. Il sistema documenta *cosa è stato osservato*, non l'identità certa dell'autore del codice.

## Importazione eventi (candidata v0.3.0)

`switchproof events --input INPUT.jsonl --out local-reports/events.json` valida la catena originale e genera una **proiezione locale privata**. Per una candidata minimizzata alla pubblicazione aggiungere `--public` (vedi [politica di esportazione](docs/EVENT_EXPORT.md)). Revisionare qualsiasi output prima di condividerlo; usare dati sintetici per le demo pubbliche. La CLI non attesta il modello upstream o l'autore di una modifica.

## Dashboard eventi (v0.3.0)

[Demo eventi (IT)](docs/dashboard-it.html) · [Demo eventi (EN)](docs/dashboard.html) · [Scenario di rischio](docs/dashboard-risk.html) · [Demo checkpoint](docs/index.html)

Per un report locale dal tuo registro di un adapter **compatibile**:

```bash
switchproof events --input INPUT.jsonl --out local-reports/events-minimised.json --public
switchproof dashboard --input local-reports/events-minimised.json \
  --out local-reports/dashboard.html --lang it
```

Apri il file HTML nel browser. La dashboard valida lo schema chiuso `switchproof-public-v1`, mostra gli hook pre/post cambio modello su una timeline per indice evento, separa alias dei modelli richiesti e upstream riportati e offre ricerca, filtri per evento/esito, paginazione, EN/IT e temi chiaro/scuro. **Non** riverifica la catena originale. Mostra separatamente successi dei processi, esiti sconosciuti, associazioni tool e uguaglianza dei digest; nessun punteggio composito. Un exit zero non prova copertura o correttezza dei test. Senza esiti noti il tasso è non disponibile, non 100%. Il flag dell’input che dichiara il controllo della catena non è autenticato indipendentemente.

Rigenera le demo pubbliche da catene sintetiche (nessun registro locale viene letto):

```bash
PYTHONPATH=src python3 examples/generate_dashboard_demo.py
```

Anche l’export minimizzato e tutte le dashboard locali richiedono revisione prima di condividerli. In `docs/` vanno solo esempi sintetici.

## Privacy e limiti

- Funziona in locale senza telemetria, richieste di rete, cloud o API key.
- Per impostazione iniziale calcola gli hash soltanto dei file `.py` (massimo 10 MiB ciascuno), escludendo directory nascoste, `.git`, `.claude`, `.continuity`, ambienti virtuali, file di build e symlink.
- Conserva percorsi relativi e SHA-256, **non il contenuto dei sorgenti**. Obiettivi, decisioni, nomi dei task e argomenti dei comandi **vengono salvati**: controlla il report prima di pubblicarlo.
- `test` esegue **solo il comando esplicitamente indicato dopo `--`**, con `shell=False`, timeout di 120 secondi e senza salvare stdout/stderr nel JSON.
- I nomi dei modelli sono etichette fornite dall'utente; la reale identità dell'upstream e il failover automatico non sono verificati indipendentemente da SwitchProof.
- I report di esempio non provano un vero cambio di modello: sono contrassegnati **SINTETICI**.
- L’importazione degli eventi è esplicita: la CLI non legge automaticamente cronologie private Claude Code o impostazioni FreeLLMAPI. Mantieni privati i log originali e i report locali.

## Sviluppo

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

Per proseguire lo sviluppo con Claude Code + FreeLLMAPI: [Passaggio di consegne](docs/NEXT_STEPS.it.md).

Documentazione: [Roadmap](docs/ROADMAP.md) · [Architettura](docs/ARCHITECTURE.it.md) · [Contributi](CONTRIBUTING.md) · [Sicurezza](SECURITY.md)

GitHub Pages può ospitare i report e le dashboard sintetiche in `docs/`, previa revisione. Il repository **non viene pubblicato automaticamente**.

Licenza MIT · © 2026 SwitchProof Lab contributors
