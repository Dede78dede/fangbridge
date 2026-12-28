# Esempi MCP sanitizzati (Fase147)

Fixture committate per checkout pulito/CI: soli nomi server e, nel
catalogo, `_status`/`enabled`/`disabled` (Fase148). Nessun
command/args/env/url/segreto. I file
locali reali (`mcp.json`, `mcp-catalog.json`, `mcp-profiles/`)
restano gitignored e hanno precedenza nel deployment personale;
il test Fase147 verifica la sincronia nomi/stati quando i locali
sono presenti. Rigenerare da locale sanitizzando, mai copiare i
file reali.
