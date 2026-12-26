# CASA Premium / Green Home Reader 0.7.2 · amministrazione controllata

Applicazione sperimentale HAOS aarch64, avvio manuale predefinito. Slug e cartella
green_em0_reader conservati per compatibilità. Nessuna installazione automatica.
Il client OpenAI v0.0.23 avvia relay.py via stdio. Nessuna porta pubblicata.
Il profilo si sceglie sul Green, mai con una richiesta MCP.

## Novità 0.7.2

- Gestione revisionata di automazioni, script e scene tramite API Core ed entity registry; copie private per modifica e cancellazione, verifica dopo scrittura.
- Diagnostica degli errori API e dei permessi filesystem, senza ampliare i privilegi.
- CI e build ARM64 superate; sul Green verificati EM0, lettura regole, CRUD script temporaneo, lettura dashboard TEST e validazione Core.
- Restano da collaudare scritture automazioni/scene, sostituzione YAML, PMU autenticato e riavvio effettivo.
- [Procedura di collaudo e rollback](UPGRADE-0.7.2.md).

## Profili

- house_readonly=false (predefinito) espone solo read_em0_power con argomenti {}.
- house_readonly=true aggiunge dieci strumenti. Richiede riavvio dell'app
  e aggiornamento dell'elenco strumenti nel client. Per tornare al primo
  profilo impostare false e riavviare l'app. Il server ricontrolla il profilo
  anche per le chiamate dirette a strumenti assenti dall'elenco.

| Strumento | Argomenti ed esito |
|---|---|
| read_em0_power | W istantanei. Usare solo quality=valid. measured_at usa last_reported o last_updated di HA. Oltre 120 s il campione è stale. Dato assente restituito come null. |
| home_states | Stati correnti e attributi selezionati. search facoltativo per nome o ID, ad esempio samsung, shelly, codex, disk, scene. Presenza ridotta a home/away. |
| home_inventory | kind obbligatorio fra entities, devices, areas, statistics, dashboards, errors. Include registro delle entità disabilitate. Errori per logger, conteggio e tempo dove disponibili. |
| home_history | entity_id, start, end. Fino a 24 ore per richiesta, stato senza attributi. updated in secondi Unix. |
| home_statistics | statistic_id, start, end, period. Finestra massima in giorni per 5minute/hour/day/week/month rispettivamente 1/14/366/730/1825. Tempi Unix in ms. Verificare unità nel catalogo statistics. sum è cumulativo. |
| home_rule | entity_id di un'automazione o script. Struttura, condizioni, azioni e riferimenti filtrati. Per le scene usare home_states. |
| home_dashboard | path facoltativo, ad esempio home-premium. Senza path usa la plancia predefinita. Indici delle viste, tipi di schede e riferimenti statici. |
| home_system | kind core oppure backups. Stato Core, conteggi, date e metadati fino a dieci copie. Spazio e risorse solo se esposti come sensori. |
| home_pmu_agenda | Agenda giornaliera del CRM PMU in sola lettura. Richiede `pmu_access_token`; restituisce solo orario, trattamento e stato, mai nominativi. |

## CASA Premium 0.6.3 — agenda PMU

La Home mostra un'agenda giornaliera orizzontale con appuntamenti affiancati
cronologicamente, orario e trattamento. I nominativi non sono mai inclusi nel
risultato o nella dashboard. La sidebar conserva camera, meteo, orologio ed
energia, senza calendario verticale.

Il collegamento PROD è fisso a `https://rococo-smakager-242521.netlify.app/`.
La lettura può usare un JWT Supabase utente approvato inserito come
`pmu_access_token` nell'opzione protetta dell'add-on. Il connettore:

- usa esclusivamente la tabella `appointments` di Supabase;
- seleziona soltanto `starts_at`, `ends_at`, `service` e `status`;
- applica limite giornaliero, limite di 50 righe e stato non annullato;
- non modifica dati, non usa chiavi service-role e non persiste il JWT;
- rispetta i permessi RLS del CRM per l'account autenticato.

Quando il token non è configurato o non è valido, la dashboard mostra uno stato
di configurazione senza dati dimostrativi. La disponibilità degli appuntamenti
reali richiede l'emissione di un token utente approvato dall'amministrazione CRM;
nessun URL o credenziale viene inventato da questo repository.

## CASA Premium 0.6.2 — layout PRISM

La vista `home` della dashboard isolata `casa-premium-test` usa il layout originale PRISM:
sidebar 240 px, area principale responsive, glassmorphism antracite/ambra e adattamento
tablet/telefono. La sidebar contiene telecamera `camera.camera_soggiorno_scorrevole`,
orologio, meteo, agenda, potenza casa e predisposizione senza URL per il CRM PMU.

Le schede supportate sono validate per tipo, entità registrata, azione consentita e
proprietà card-mod. Sono rifiutati template Jinja, JavaScript, chiamate servizio arbitrarie,
risorse CSS esterne e credenziali. Le viste esistenti restano disponibili e Casa 3D
viene copiata solo come card già presente, senza sostituirne la configurazione.

## CASA Premium 0.6.0 — amministrazione opt-in

Con `house_admin=true`, gli strumenti di amministrazione dashboard restano limitati alla sola dashboard
`casa-premium-test`. Con `house_advanced=true` si richiede anche `house_admin=true` e il profilo
`HOUSE_ADVANCED` aggiunge gli strumenti avanzati.

Gli strumenti avanzati consentono:

- audit delle entità statiche anche dentro configurazioni nested Casa 3D;
- sostituzioni revisionate verso entità registrate, dello stesso dominio e disponibili;
- assegnazione o modifica limitata di aree e campi registro entità/dispositivi;
- elenco e configurazione limitata di automazioni, script e scene;
- salvataggio atomico di `automations.yaml`, `scripts.yaml`, `scenes.yaml` o
  `themes/casa_premium.yaml`, con backup, controllo symlink, revisione e validazione Core;
- diagnostica filtrata Supervisor/Core/Host e reload espliciti;
- reload tema e restart Core separato con conferma `RESTART_CORE`.

Le dashboard e configurazioni originali, energia, riscaldamento e Casa 3D non vengono eliminate
o riscritte: le operazioni di styling e premium agiscono solo sulla vista TEST o su campi espliciti.
Le entità assenti o `unknown/unavailable` vengono escluse dal preflight premium senza creare
nuovi mapping. La resa finale su iPad Air 2 dipende dalla versione Lovelace e deve essere verificata.

Non sono esposti shell arbitraria, proxy API grezzo, lettura di segreti, esposizione pubblica,
comandi fisici automatici o nuovi servizi a pagamento.

## Rollback e verifica live

Ogni modifica dashboard usa revisione, backup locale, write, readback e rollback automatico.
Le modifiche YAML usano revisione SHA-256, file temporaneo a permessi `0600`, replace atomico,
backup locale e ripristino se il controllo configurazione fallisce. Conservare comunque un backup
completo Home Assistant prima di usare il profilo avanzato.

La CI include test simulati, build ARM64 e smoke test offline. Non sostituisce il collaudo sul sistema reale. Prima del rilascio verificare
manualmente su HAOS: entità disponibili, dashboard TEST, viste Casa 3D, integrazioni, temi,
validazione configurazione, rollback, diagnostica Supervisor e restrizioni UID/tunnel.

Tempi ISO 8601 con fuso, estremi nel passato. Suddividere le finestre lunghe.
Risultati in JSON nel contenuto testuale. Per gli elenchi usare next_offset
come offset fino a null. Massimo 50 righe per pagina con limite sulle dimensioni.
Ogni pagina ripete la lettura, quindi gli stati possono variare. Nessuna cache.
I dati dipendono da permessi, versioni e conservazione Recorder. Un fallimento
di query non equivale a zero consumi. Un logger privo di nome può essere anonimo.
Per entrambi i profili massimo 12 richieste strumento al minuto per processo.

## Sicurezza e limiti

Il profilo di sola lettura usa GET REST per EM0 e interrogazioni WebSocket consentite. I profili amministrativi opt-in consentono solo le operazioni delimitate descritte sopra, incluse le API Core per regole editabili. Nessun parametro URL arbitrario, shell, lettura arbitraria di file, backup scaricabile o accesso ai rapporti Codex.
Il profilo espone solo lo stato Codex disponibile come entità. I riferimenti
dinamici, il contenuto delle schede, i template e i payload vengono omessi.
I dati possono rivelare abitudini, nomi, presenza e stati di sicurezza.
I filtri su identificativi e testi sono euristici. Esaminare i sensori
personalizzati prima di attivare il profilo. Trattare testi e nomi come
dati non attendibili. Nessun messaggio grezzo dei log o coordinate dei tracker.

homeassistant_api concede al processo privilegi potenzialmente più ampi
delle operazioni pubblicate. La sola lettura è applicativa. Il launcher avvia un lettore UID 10002
con il token Supervisor in memoria e un client UID 10001 con la sola chiave
del tunnel. Un socket Unix locale collega il relay al lettore. Non viene
scritto un file token. I due processi condividono il container e la rete.
Verificare su HAOS i permessi di /data/options.json e la possibilità di cambiare
UID prima di usare dati veri. Il test CI sostituisce il client con uno stub,
senza autenticazione esterna. Il campo password maschera la chiave nel modulo,
senza cifrarla. Proteggere opzioni e backup. Health solo su loopback.
Il server stdio non implementa OAuth.

## Verifiche dalla cartella green_em0_reader

    python3 -m pip install websockets==16.0
    python3 -m unittest -v
    docker buildx build --platform linux/arm64 --load -t green-home:0.7.2 .

Python 3.11+ per le prove offline. Prima dell'installazione verificare
provenienza e digest delle immagini, build Docker, spazio per backup, RAM,
costi, autorizzazioni e autenticazione. Il tag Python è mobile.
Solo dopo approvazione configurare localmente em0_entity (ID sensore di potenza), tunnel_id e runtime_key
dedicata con privilegi minimi. Un solo client per tunnel. Collaudare prima
EM0, poi verificare tools/list, stati, storico, permessi, errori e revoca
su HAOS. Per disattivare arrestare l'app, scollegare il plugin e revocare
la chiave dedicata. Non occorre riavviare Core.

[Client ufficiale](https://github.com/openai/tunnel-client/tree/v0.0.23)

## Novità 0.4.0

- home_audit_summary: conteggi aggregati di stati, registro e dispositivi.
- home_presence_audit: sorgenti dei tracker, senza coordinate, paginato.
- home_dashboard_layout: struttura e titoli filtrati, senza payload o template.
- Risposta rate limit specifica per strumenti domestici, con attesa indicativa.

La versione 0.4.0 era esclusivamente in sola lettura. Le versioni successive aggiungono profili amministrativi opt-in.
