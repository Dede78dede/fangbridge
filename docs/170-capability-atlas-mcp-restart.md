# Fase170 — MCP profile restart assistito

CodeWhale 0.10.5: `mcp connect` non si attacca a sessione running; attach mid-session non dimostrato. MCP aggiuntivi via profilo: plan, operator ok, restart-ack, checkpoint server precedenti, backup mcp.json 600, apply profilo, verifica status dopo restart, deactivate mcp-profile ritorno core-lite pending restart.
Fixture test dimostra apply core/ritorno core-lite. In CI/config esempi: plan-only, nessuna scrittura personale.
