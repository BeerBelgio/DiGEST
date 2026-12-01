# Activity / Generative Lab — proposta architetturale 0.1
PRIVATE · EXPLORATORY · NO PUBLICATION · NO DES CHANGES

## Scope
Nome di lavoro, non nome approvato. Motore di rappresentazione creativa di attività, utilizzabile senza adottare il DES. DES rimane fonte autorevole del proprio ecosistema; nessun altro sistema è obbligato a replicarne la governance. INDEX HTML 0.22.0 è riferimento UX (archive commit `5370845e082addc2fbe49a68eeeaa431e4b0cc31`): header, introduzione, rack, caricamento locale, stage e controls affiancati, diagnostica/export. CSS e HTML nuovi, nessun asset INDEX copiato; palette e organizzazione ispirate all'originale. Nessuna nuova licenza assegnata.

## Contratto oggi
- `runtime/` è il Pilot 01 Studio 37 invariato (35 file non-font). `contract.py` è strettamente specifico a Studio 37: otto contatori canonici e otto identità sintetiche. Non è un contratto generico.
- `playground.py` è il livello applicativo locale del Pilot 02 con validazione JSON in bozza. `web/` è il workbench. Anteprima non scrive; apply vincolato a revisione e SHA bundle; reset e restore espliciti. Nessun publisher.
- `REVIEW.html`: viewer offline di tre snapshot realmente generati; non è il renderer né una simulazione del backend. No input arbitrari.
- `docs/pilot02-*` conserva prove storiche non sostitutive dei test correnti.

## Confini futuri (non implementati)
1. Adapter di acquisizione: API/export autorizzati, provenienza e dati minimizzati. Il Data Acquisition Lab decide fattibilità, accessi e quote; non assumere disponibilità di API social.
2. Activity contract indipendente dal DES: identità stabili, osservazioni/eventi e unità, qualità, idempotenza, tempo e versioni. Supportare campi mancanti senza inventare valori. Non congelare uno schema generico partendo solo dal primo renderer.
3. Stato: interfaccia per renderer stateless o stateful, con serializzazione/checkpoint versionati. Preview come funzione di input + stato, commit come transazione esplicita. Le regole di maturità botanica restano Studio 37-specifiche; non sono il modello di stato universale.
4. Renderer: descrizione delle capability, input accettato, compatibilità e mapping specifici; adapter fra contract e renderer. Studio 37 conserva identità artistica e marchio. Nessuna promessa di 1/5/12 nuclei o metriche dinamiche.
5. Output: SVG già disponibile; PNG/social ratio e publishing sono studi separati. Privacy, licenze, portabilità, hardening e UX sono gate prima di qualsiasi distribuzione.

Non adottare automaticamente le licenze INDEX nel nuovo progetto. La direzione PolyForm Noncommercial citata nel DES è una proposta futura; verifica diritti, marchio e licenze dipendenze prima di pubblicare. M PLUS Rounded 1c resta OFL-1.1; i binari non sono nel pacchetto, vengono ripristinati dal materiale del proprietario.
