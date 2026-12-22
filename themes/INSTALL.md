# CASA Premium — installazione tema
Il tema è separato dall'add-on: non richiede nuovi permessi di accesso alla configurazione.
1. Eseguire un backup di Home Assistant.
2. Copiare casa_premium.yaml in /config/themes/casa_premium.yaml con un editor autorizzato.
3. Verificare che configuration.yaml includa frontend: con themes: !include_dir_merge_named themes. Se frontend esiste, integrare la chiave senza duplicare la sezione o sostituire temi esistenti.
4. Verificare la configurazione prima di qualsiasi riavvio. Se il supporto ai temi era già configurato, eseguire frontend.reload_themes; altrimenti riavviare Home Assistant dopo la verifica.
5. Selezionare Casa Premium e modalità scura nel profilo dedicato al pannello iPad. Verificare le altre viste prima di applicare il tema ad altri profili.
6. Dopo l'aggiornamento dell'add-on, usare home_admin_revision e home_admin_style_dashboard sulla dashboard TEST.
Rollback: selezionare il tema precedente; ripristinare la configurazione dal backup se necessario. Non eliminare le dashboard originali.
Il tema e la resa sul dispositivo richiedono collaudo reale. La funzione di styling non modifica la vista Casa 3D.
