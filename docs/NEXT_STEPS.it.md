# Passaggio di consegne — candidata v0.3.0

SwitchProof Lab è un repository separato dal laboratorio Claude Code + FreeLLMAPI e non modifica il gateway né gli hook locali. I registri reali restano privati.

## Verifica finale locale

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 examples/generate_dashboard_demo.py
```

Aprire `docs/dashboard-it.html` e `docs/dashboard-risk.html` in un browser. Verificare cambio lingua e tema, ricerca, filtri e paginazione. Le demo sono sintetiche. Per un report locale usare il comando `events --public` su un registro compatibile e poi `dashboard`; vedi il [README](../README.it.md).

## Prima della pubblicazione

Seguire la [checklist](GITHUB_RELEASE_CHECKLIST.md). Verificare file e cronologia Git, titolarità e licenza. Non copiare report o impostazioni locali. Non pubblicare senza autorizzazione esplicita. Le evidenze non dimostrano l’upstream effettivo o la correttezza completa del codice.
