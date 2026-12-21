# Green EM0 Reader · fase 9.3

Prototipo HAOS aarch64, avvio manuale. Nessuna installazione o attivazione automatica.
Il client OpenAI v0.0.23 esegue server.py via stdio. Un solo strumento
`read_em0_power` con argomenti {} legge lo stato corrente di EM0, senza storico.
Risposta JSON nel contenuto testuale MCP. Usare il valore solo con quality=valid.
measured_at indica il timestamp HA (last_reported, altrimenti last_updated),
senza garanzia di coincidenza con il campionamento fisico. Oltre 120 secondi
il dato è stale. Se manca il dato, power_w è null. Limite per processo di 12
letture/minuto, timeout socket 5 s e un solo nuovo tentativo per errori temporanei.

## Verifiche offline dalla directory green_em0_reader

    python3 -m unittest -v
    docker buildx build --platform linux/arm64 --load -t green-em0:0.1.0 .

Python 3.11+ per i test. Il secondo comando richiede Docker con supporto arm64.
Prima di installare, verificare provenienza e digest delle immagini, build,
spazio per backup e RAM. La base Python usa un tag mobile. Nessuna garanzia
di riproducibilità binaria. Nessun workflow di pubblicazione aggiunto.

## Limiti e collaudo futuro

- Il manifest autorizza l'API Home Assistant. Il vincolo a una sola lettura
  è applicato dal codice. L'autorizzazione sottostante può essere più ampia.
  Launcher e client condividono il container. Il token Supervisor viene scritto
  con permessi privati in /run/em0/token, fuori da /data. Trattare il client
  come componente fidato. Nessuna porta pubblicata, health solo su loopback.
- Prima della configurazione verificare workspace, costi e autorizzazioni.
  Solo dopo approvazione inserire localmente tunnel_id e runtime_key dedicata
  con privilegi minimi. Il campo password maschera la chiave nell'interfaccia.
  Proteggere opzioni e backup. Nessun segreto in Git, chat o screenshot.
- Un solo client attivo per il tunnel. Verificare autenticazione del connettore
  separatamente. Il server stdio non implementa OAuth. Non esporlo su Internet.
- Verificare tools/list, confrontare W e orari con HA, misurare risorse,
  simulare lettura assente e provare arresto e revoca. In caso di connessione
  assente il client chiamante deve segnalare l'errore senza riproporre dati.
  Per disattivare arrestare l'app, revocare la chiave dedicata e scollegare
  il plugin. Non riavviare Core. Nessun controllo di dispositivi previsto.

[Client ufficiale](https://github.com/openai/tunnel-client/tree/v0.0.23)
