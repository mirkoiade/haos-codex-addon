# Casa Mirko Admin — implementation contract

Owner-authorized ordinary dashboard work; destructive changes require separate approval. Default off, enabled locally. Preserve existing reader and tunnel isolation. First write scope: only a separately created storage dashboard at casa-premium-test; no existing dashboard deletion, no service calls, no shell, no arbitrary YAML or file writes. Use typed fixed operations, validate native card schemas and entity references, reject templates and action payloads except fixed local navigation, store pre-change configuration locally, compare revision before save, read back after save, restore on failure, and record operation metadata without credentials. Custom Casa 3D card requires inspection of existing configuration before copying. Expand scope to registry and automations only after live acceptance tests. No release until offline tests and local opt-in are verified.

## 0.6.0 advanced boundary

- `HOUSE_ADMIN` and `HOUSE_ADVANCED` default to disabled. Advanced operations require both flags.
- Dashboard writes remain isolated to `casa-premium-test`; original dashboards, Casa 3D, energy and heating views are preserved.
- Registry writes are limited to existing areas and bounded entity/device fields.
- Rule management is limited to automation, script and scene list/get/create/update/delete operations.
- YAML writes are allowlisted to the four supported paths, reject symlinks and secret references, use atomic backups and roll back on validation failure.
- Physical-control services are not arbitrary: only existing fixed lighting/climate targets and fixed reload/restart operations are accepted.
- Supervisor diagnostics are filtered and maintenance operations require explicit confirmation where destructive.
