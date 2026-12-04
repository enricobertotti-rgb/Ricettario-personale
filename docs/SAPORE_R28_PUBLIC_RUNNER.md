# Sapore — runner R28/R30 consolidato

Un job nel workflow `.github/workflows/sapore-private-writer-public-runner.yml`, un lock e un ingresso software nel checkout privato: `python -m tools.sapore_runner`.

- status: osservazione del gate senza segreti o checkout privato.
- audit: regressioni e controlli in sola lettura.
- apply: inbox seriale, audit, export, persistenza CAS/readback e continuazione R30.
- finalize: riconciliazione del QA esatto, nessun nuovo lotto.

Il gate SAPORE_R28_ENABLED resta obbligatorio per apply/finalize ed è verificato anche dal codice privato. L'artefatto sapore-admission-run-attempt espone solo osservazione e provenienza pubbliche, mai dati o log privati. Non sostituisce il gate al momento dell'esecuzione.

Contratto e ruoli correnti sono definiti nel repository privato, config/operations.json e docs/SAPORE_COORDINAMENTO_GENERALE.md. Lo Specialista e i vecchi task sospesi non vengono riattivati. La versione precedente di questa guida è conservata nella quarantena, non è un ordine operativo.

Conservare runtime indipendente in app/. Nessuna modifica diretta ai dati editoriali per manutenzione del runner. Complete richiede ricevute, digest, commit, Pages/QA e journal; una run verde o Pending non bastano.
