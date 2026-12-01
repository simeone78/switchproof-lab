# Security / Sicurezza

**EN**: Do not publish private snapshots without review: even without code contents they contain file names, goals, task names and explicit test command arguments. The `test` subcommand executes the user-supplied command, never a command taken from an imported JSON document. Do not run commands copied from untrusted reports. Report suspicious behavior via a private maintainer contact method once the public repository has one; do not include secrets in public issues.

**IT**: Non pubblicare checkpoint privati senza revisione: anche senza codice contengono nomi dei file, obiettivi, nomi dei task e argomenti dei comandi di test. Il comando `test` esegue solo il comando fornito dall'utente, mai uno ricavato da JSON importati. Non eseguire comandi copiati da report non attendibili. Quando sarà disponibile un canale privato del maintainer, usalo per segnalazioni di sicurezza e non condividere segreti nelle issue pubbliche.


**EN**: The default event export is private. The minimised projection (`--public`) is not anonymous; it still reveals order, relationships and outcomes. Only synthetic data may be included in the repository demos. Dashboard validation checks schema, not authenticity. See [event export policy](docs/EVENT_EXPORT.md).

**IT**: L’export eventi predefinito è privato. La proiezione minimizzata (`--public`) non è anonima: rivela ordine, relazioni ed esiti. Nelle demo del repository usare solo dati sintetici. La validazione dashboard verifica lo schema, non l’autenticità. Vedi [politica export](docs/EVENT_EXPORT.md).
