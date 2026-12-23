## 0.6.2

- Layout CASA Premium PRISM originale per la dashboard isolata `casa-premium-test`.
- Sidebar con telecamera Reolink, meteo, agenda, dati energetici e predisposizione CRM PMU senza URL o credenziali inventati.
- Layout responsive PRISM per iPad, iPhone e desktop; controlli stanza e navigazione alle viste esistenti.
- Validazione sicura di layout-card, Mushroom, schede PRISM e proprietà card-mod, senza template, servizi o risorse esterne arbitrarie.
- Telecamera soggiorno obbligatoria nella sidebar e preservazione integrale della vista Casa 3D.
- Nuovi test negativi PRISM, card-mod, preflight entità, backup e rollback.

## 0.6.0

- CASA Premium Advanced Admin: dashboard TEST, audit annidato di Casa 3D, sostituzione entità, registro aree, entità e dispositivi.
- Gestione limitata di automazioni, script e scene con revisioni e letture di riscontro.
- Revisione, scrittura atomica e rollback per quattro file YAML allowlist, con controllo symlink e configurazione.
- Diagnostica filtrata Supervisor/Core/Host e operazioni di reload esplicite.
- Restart Core separato con conferma testuale; nessuna shell arbitraria o proxy API.
- Preflight entità e fallback responsive per premium home, preservando esattamente le configurazioni Casa 3D esistenti.
- Profili HOUSE_ADMIN e HOUSE_ADVANCED disabilitati per default.
- Test mockati (46), smoke check amd64/ARM64 e CI sui PR verso `codex/advanced-admin-060`.
- Rollback con readback registri entità/dispositivi, rollback delle automazioni/script/scene e backup YAML persistente.

## 0.3.1

Corretto il formato dei log richiesto da tunnel-client. Opzioni esistenti invariate.
