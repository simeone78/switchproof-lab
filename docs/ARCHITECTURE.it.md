# Architettura (IT)

## Componenti

- `core.py`: inventario SHA-256 dei file `.py`, schema dei checkpoint e confronto deterministico.
- `cli.py`: comandi espliciti `snapshot`, `test`, `compare`, `demo`, `events`, `dashboard`.
- `report.py`: HTML locale con CSS/JS incorporati, selettore EN/IT e testo fornito dall'utente correttamente escapato.
- `demo.py`: dati dichiaratamente sintetici, non una prova reale di instradamento AI.

- `events.py`: controllo catena eventi e manifest, proiezione privata e funzioni HMAC a chiave condivisa.
- `public_export.py`: proiezione minimizzata `switchproof-public-v1` a schema chiuso con alias per export.
- `dashboard.py`: validazione dello schema della proiezione e rendering HTML statico; controlli del browser basati su testo e attributi DOM, senza script generati dai dati. Non riverifica i digest sorgente.

Vedi [politica export eventi](EVENT_EXPORT.md) per i limiti di divulgazione. Nessuna proiezione o dashboard prova l’identità dell’upstream.

## Livelli di evidenza

1. **Dichiarazioni dell'utente:** obiettivo, decisioni, task, modello richiesto. Non sono fatti indipendentemente verificati.
2. **Osservato localmente:** hash SHA-256 e codice d'uscita del sottoprocesso eseguito esplicitamente dalla CLI. Il comando è scelto dall'utente e può essere insufficiente o modificare file.
3. **Non osservato:** identità effettiva dell'upstream, failover del gateway, autore delle modifiche, tool context nascosto, correttezza completa dei requisiti.

Un task appena completato supera il controllo solo quando un test locale registrato cita quel task, ha exit code 0, non modifica i sorgenti durante il test e contiene gli hash identici al checkpoint successivo. È una regola meccanica, non una certificazione della qualità del task. Se il codice cambia dopo il test, la prova non è più corrente.

## Dati e privacy

I checkpoint non includono i contenuti dei sorgenti. Obiettivi, decisioni, nomi dei task, percorsi, argomenti dei comandi e SHA-256 possono tuttavia rivelare dettagli. Niente rete o telemetria. I JSON non sono firmati né resistenti a manomissioni. Il modello richiesto non costituisce prova dell'upstream reale.

## Cosa non è SwitchProof

Non è un installatore automatico di hook Claude Code, un proxy, un router di provider, un sistema di firma a chiave pubblica o attestazione verificabile indipendentemente, un verificatore di qualità completo, un'app GitHub online o una garanzia generale di continuità.
