# Green Home Reader 0.7.2

## Prima dell'aggiornamento

1. Verificare che CI e build ARM64 siano passate per il commit candidato.
2. Registrare la versione Core e Supervisor e verificare la disponibilità di
   un ambiente di collaudo con le stesse versioni. Conservare un backup
   ripristinabile del Green con Reader 0.7.1, dati e opzioni. Tenere il backup
   in una posizione privata.
3. Nel sistema di collaudo verificare la disponibilità di un sensore EM0, di
   regole usa e getta per ogni dominio e di configurazioni YAML di prova.
   Per installare in produzione attendere l'approvazione esplicita.

## Installazione approvata e collaudo

1. Nell'interfaccia di Home Assistant aggiornare la sorgente dell'add-on al
   commit approvato. Verificare che la scheda riporti Green Home Reader 0.7.2.
   Arrestare 0.7.1 e applicare l'aggiornamento dall'interfaccia. Conservare le
   opzioni, avviare manualmente e verificare versione MCP e lettura EM0.
2. In collaudo, con i flag già autorizzati, provare `list` e `get` per
   automazioni, script e scene. Includere un'entità rinominata, una scena
   creata dall'editor e una regola priva di voce editabile. Verificare
   che la risposta contenga la revisione e lo schema filtrato.
3. In collaudo usare la revisione di `list` per `create` e quella di
   `get` per `update` o `delete`. Usare soltanto regole di prova. Verificare
   che Core rifiuti configurazioni invalide e che una revisione scaduta
   impedisca la scrittura. Controllare le copie private create per aggiornamenti
   ed eliminazioni. Se il tool restituisce `readback_mismatch`, fermare le
   scritture e confrontare il risultato con la copia prima di decidere il recupero.
4. Per `access_denied` con categoria `yaml_filesystem`, verificare nel
   container la scrivibilità del mount e i permessi di attraversamento e
   scrittura della directory padre per UID 10002, inclusa `.casa-backups`.
   Confrontare soltanto metadati e codici HTTP. Per regole editabili usare
   l'editor Core, che valida il singolo elemento e opera con l'identità di Core.
   Per un intero file YAML applicare la modifica tramite il flusso locale
   già autorizzato, dopo backup, revisione del diff e controllo configurazione.
   Evitare modifiche a proprietario, ACL o permessi globali per far passare il tool.
5. Confrontare il comportamento di letture, dashboard e PMU con la versione
   installata tramite controlli in sola lettura già autorizzati.

## Rollback

Arrestare 0.7.2. Ripristinare add-on e dati 0.7.1 dal backup precedente
dall'interfaccia di Home Assistant, quindi avviare e verificare versione,
connessione MCP e lettura EM0. Il ripristino dell'add-on non ripristina i file
della configurazione Core. Se il collaudo ha modificato un elemento di prova,
ripristinarlo dalla copia specifica con il flusso locale autorizzato e validare
Core. In caso di dubbi sulla configurazione live, conservare i log sanitizzati
e sottoporre il diff a revisione prima di ripristinare file condivisi.
