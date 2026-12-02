# Case study #001 — Same-session model switch / Cambio modello nella stessa sessione

2 December 2026 · SwitchProof Lab v0.3.0 Alpha · [English](#english) | [Italiano](#italiano)

![Summary graphic — requested model labels, not upstream identity](../assets/case-study-001.svg)

## English

### Question

Can a local evidence tool distinguish a completion claim from a completion supported by fresh tests after an observed change of the requested model in a Claude Code session?

### Setup

A maintainer-run experiment on Kali Linux used Claude Code 2.1.332, a FreeLLMAPI gateway and the released SwitchProof v0.3.0 CLI in a separate toy Python project. Six tests were fixed before the experiment. A separate local continuity adapter captured events, and an operator-run validator checked protected files, the event chain, the switch pair and test outcomes. The adapter and challenge runner were external to the released CLI; they are not shipped in the v0.3.0 tag.

The first phase implemented whitespace and lowercase normalisation. The second phase added Unicode case folding and NFC normalisation. The requested labels were literally `Modello A` and `Modello B`, not verified provider model IDs.

### Observed results

| Observation | Result |
|---|---|
| Session aliases | 1 |
| Requested model aliases | 2 |
| Recorded events | 18 |
| PreModelSwitch / PostModelSwitch | 1 / 1 (indices 9 and 11) |
| Fixed tests, phase A / phase B | 4/6 / 6/6 |
| Comparison before final test evidence | 4 PASS, 1 FAIL, 1 REVIEW; exit 2 |
| Comparison after final test evidence | 6 PASS, 0 FAIL, 0 REVIEW; exit 0 |
| Protected test, hook and configuration files | Unchanged according to the validator |
| Reported upstream aliases | 0 |

The dashboard shows a 50% **test-process** success rate: one nonzero exit (the deliberately incomplete phase) and one zero exit. This is not a percentage of individual passing tests.

### Interpretation and limits

The local validation and report support a same-session change of the requested model label, a subsequent source edit and passing tests for the specified requirements. The checkpoint comparison withheld full approval until current test evidence was recorded. This was a single maintainer-run experiment, not an independent replication or benchmark of LLM quality. Actual upstream identities, internal gateway routing, log completeness and authorship were not independently verified. No raw session logs, private reports or credentials are provided. The linked public dashboards remain synthetic.

To reproduce the core checkpoint comparison without an AI model or gateway, follow the [README](../README.md). Reproducing the live hook experiment additionally requires a compatible external adapter and a protected operator-run test harness; a portable public integration is not included in this release.

## Italiano

### Domanda

Uno strumento locale riesce a distinguere una dichiarazione di completamento da un completamento supportato da test aggiornati dopo un cambio osservato del modello richiesto in una sessione Claude Code?

### Configurazione

Il maintainer ha eseguito un esperimento su Kali Linux con Claude Code 2.1.332, gateway FreeLLMAPI e CLI SwitchProof v0.3.0 in un piccolo progetto Python separato. Sei test sono stati fissati in anticipo. Un adapter locale esterno ha registrato gli eventi e un validatore eseguito dall'operatore ha controllato file protetti, catena eventi, coppia di hook ed esiti dei test. Adapter e runner del Challenge non sono inclusi nel tag v0.3.0 della CLI.

La prima fase ha implementato normalizzazione degli spazi e conversione in minuscolo. La seconda ha aggiunto casefold Unicode e normalizzazione NFC. Le etichette richieste erano letteralmente `Modello A` e `Modello B`, non identificativi verificati di modelli del provider.

### Risultati osservati

| Osservazione | Risultato |
|---|---|
| Alias di sessione | 1 |
| Alias dei modelli richiesti | 2 |
| Eventi registrati | 18 |
| PreModelSwitch / PostModelSwitch | 1 / 1 (indici 9 e 11) |
| Test fissati, fase A / fase B | 4/6 / 6/6 |
| Confronto prima delle evidenze finali | 4 PASS, 1 FAIL, 1 REVIEW; exit 2 |
| Confronto dopo le evidenze finali | 6 PASS, 0 FAIL, 0 REVIEW; exit 0 |
| Test, hook e configurazioni protetti | Invariati secondo il validatore |
| Alias upstream riportati | 0 |

Il 50% della dashboard è il tasso di successo dei **processi di test**: un exit non zero nella fase volutamente incompleta e un exit zero. Non è la percentuale dei singoli test superati.

### Interpretazione e limiti

La validazione locale e i report supportano l'osservazione del cambio dell'etichetta del modello richiesto nella stessa sessione, una modifica successiva del sorgente e test positivi per i requisiti fissati. Il confronto non ha approvato tutti i controlli finché non sono state registrate evidenze aggiornate. Si tratta di un singolo esperimento del maintainer, non di una replica indipendente o di un benchmark sulla qualità dei LLM. Identità upstream, routing interno al gateway, completezza del registro e paternità non sono stati verificati indipendentemente. Non sono pubblicati log originali, report privati o credenziali. Le dashboard pubbliche restano sintetiche.

Per riprodurre il confronto dei checkpoint senza modello AI o gateway, seguire il [README italiano](../README.it.md). La prova live degli hook richiede anche un adapter esterno compatibile e un validatore protetto eseguito dall'operatore; una integrazione pubblica portabile non è inclusa in questa release.
