# Green Home Reader 0.4.0 · consultazione domestica

Prototipo sperimentale HAOS aarch64, avvio manuale. Slug e cartella
green_em0_reader conservati per compatibilità. Nessuna installazione automatica.
Il client OpenAI v0.0.23 avvia relay.py via stdio. Nessuna porta pubblicata.
Il profilo si sceglie sul Green, mai con una richiesta MCP.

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

Tempi ISO 8601 con fuso, estremi nel passato. Suddividere le finestre lunghe.
Risultati in JSON nel contenuto testuale. Per gli elenchi usare next_offset
come offset fino a null. Massimo 50 righe per pagina con limite sulle dimensioni.
Ogni pagina ripete la lettura, quindi gli stati possono variare. Nessuna cache.
I dati dipendono da permessi, versioni e conservazione Recorder. Un fallimento
di query non equivale a zero consumi. Un logger privo di nome può essere anonimo.
Per entrambi i profili massimo 12 richieste strumento al minuto per processo.

## Sicurezza e limiti

Il solo GET REST è la lettura EM0. Per gli altri strumenti house.py usa
ws://supervisor/core/websocket con elenco chiuso di interrogazioni. Nessun
servizio, esecuzione di task, scrittura su Home Assistant, parametro URL,
lettura arbitraria di file, backup scaricabile o accesso ai rapporti Codex.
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
    docker buildx build --platform linux/arm64 --load -t green-home:0.3.0 .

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

La versione rimane esclusivamente in sola lettura. Il ramo sperimentale richiede test e collaudo prima della distribuzione.
