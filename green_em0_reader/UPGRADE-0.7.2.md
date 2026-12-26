# Collaudo e rilascio di Green Home Reader 0.7.2

## Identificare i sorgenti

- Produzione 0.7.1: `codex/green-em0-9-3` a
  `a27d1da2954ea3b84c93114291118eb9e8ab7b14`.
- Candidato integrato: `staging/green-reader-072`. Prima del collaudo annotare
  lo SHA restituito da `git ls-remote` e verificare che sia lo stesso del run CI
  riuscito. Ricontrollarlo subito prima di installare.
- Sorgente di recupero 0.7.1: `backup/green-reader-071-20261226`. Verificare che
  punti al commit di produzione. Il backup completo è sul Toshiba
  `CASA_BACKUP`; conservarlo e verificare che sia disponibile per il ripristino.

## Collaudare su un sistema separato

1. Replicare le versioni Core e Supervisor del Green. Aggiungere
   `https://github.com/mirkoiade/haos-codex-addon#staging/green-reader-072`
   in **Impostazioni → App (o Componenti aggiuntivi) → Store → Repository**.
   Supervisor include la sorgente nell'identità del repository. Nel negozio
   controllare la provenienza e la versione 0.7.2 prima dell'installazione.
2. Usare un tunnel di prova e i soli flag già autorizzati. Verificare avvio
   manuale, handshake MCP 0.7.2, riconnessione, profilo degli strumenti e lettura
   EM0. Verificare che i tool amministrativi siano assenti con i flag disattivati
   e che la configurazione avanzata richieda entrambi i flag.
3. Provare `list` e `get` per automazioni, script e scene. Includere un'entità
   rinominata e una regola priva di voce editabile. Per le sole regole usa e
   getta usare la revisione di `list` per `create` e quella di `get` per
   `update` o `delete`. Verificare rifiuto della revisione obsoleta,
   validazione Core, rilettura e copie private. In caso di `readback_mismatch`
   sospendere le scritture e confrontare la copia prima del recupero.
4. Verificare le letture di CASA Premium e la resa del dashboard di prova.
   Per PMU verificare rifiuto senza autorizzazione e risposta filtrata con
   credenziali di test. Non includere token o dati personali nei log.
5. Se `access_denied` riporta `yaml_filesystem`, verificare i metadati del
   mount e i permessi di attraversamento e scrittura della directory padre
   per UID 10002, inclusa `.casa-backups`. Per l'intero file YAML usare il
   flusso locale già autorizzato, con backup, revisione del diff e controllo
   configurazione. Per singole regole editabili usare l'editor Core.

## Pubblicazione operativa e passaggio sul Green

Dopo CI verde, collaudo separato e approvazione esplicita, usare la sorgente
staging verificata oppure un riferimento di rilascio immutabile con lo stesso
SHA. La pubblicazione GitHub dello staging rende disponibile il sorgente.
L'installazione viene eseguita separatamente dall'operatore.

1. Annotare la sorgente e l'identificativo dell'add-on 0.7.1, le opzioni e lo
   stato di avvio. Conservare opzioni e riferimenti del tunnel in un posto
   protetto. Verificare l'accesso al backup prima di procedere.
2. Nel Green aggiungere la sorgente approvata allo Store e controllare che
   mostri il Reader 0.7.2. Una sorgente diversa può produrre un'istanza con
   identificativo e spazio dati distinti. Lasciare 0.7.1 installato per il
   ritorno rapido. Configurare il nuovo Reader con le stesse opzioni già
   autorizzate tramite l'interfaccia, mantenendo l'avvio manuale.
3. Arrestare 0.7.1 prima di avviare 0.7.2 con lo stesso tunnel. Verificare
   versione MCP, profili, riconnessione e letture EM0, CASA Premium e PMU.
   Limitare la verifica sulla produzione alle letture già autorizzate.

## Rollback

1. Arrestare 0.7.2, quindi riavviare l'istanza 0.7.1 conservata con le sue
   opzioni originali. Verificare versione MCP, tunnel e lettura EM0. Tenere
   una sola istanza attiva per tunnel.
2. Se l'istanza originale o i suoi dati non sono disponibili, ripristinare
   l'add-on e i suoi dati dal backup sul Toshiba `CASA_BACKUP` tramite
   **Impostazioni → Sistema → Backup**. Il ramo di recupero conserva il
   sorgente 0.7.1. Una sorgente con altro URL può avere un altro identificativo
   e richiedere la configurazione manuale delle opzioni.
3. Il ripristino dell'add-on non annulla modifiche ai file di Core. Usare le
   copie specifiche delle sole modifiche approvate, rivedere il diff e
   validare Core prima di ogni ripristino dei file condivisi.
