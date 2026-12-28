# 116 — Fase90 avviso orari costo elevato

Data verifica: 2026-12-25. operator: non utilizzare CodeWhale fino a
domani; mettere avviso orari costo elevato. Nessun CodeWhale eseguito
per implementare/testare questa fase, nessun push, pinning esclusa.

## Tariffe verificate

DeepSeek ufficiale (Models & Pricing / API Docs updates): peak/off-peak
dal 2026-08-16, off-peak meta prezzo. Peak lunedi-venerdi
01:00-04:00 e 06:00-10:00 UTC, escluse festivita pubbliche cinesi;
weekend e festivita cinesi off-peak tutto il giorno.

| Modello | Peak input miss/cache-hit/output USD/1M | Off-peak |
|---|---:|---:|
| deepseek-flash | 0.30 / 0.006 / 1.20 | 0.15 / 0.003 / 0.60 |
| deepseek-v4-pro | 1.32 / 0.044 / 3.96 | 0.66 / 0.022 / 1.98 |

Europe/Rome: inverno peak 02:00-05:00 e 07:00-11:00; ora legale
03:00-06:00 e 08:00-12:00. Il codice definisce finestre UTC e converte
con `zoneinfo`, quindi DST automatica.

Provider usati: OpenRouter puo applicare gli stessi override peak ai
modelli DeepSeek first-party paid; modelli free e altri host possono
essere flat/free. Per Groq, Gemini, Cloudflare, Cohere, ZAI, NVIDIA e
free-pool non e stato trovato un peak orario analogo nelle tariffe
ufficiali consultate: valgono quota/rate/reset, non prezzo x2 orario.
Questa e assenza di evidenza, non garanzia permanente: riverificare.

## Implementazione

Fonte unica `config/budget-policy.toml` sezioni `[peak_pricing]` e
`[codewhale_ban]`: timezone Europe/Rome, action block/warn, finestre
UTC, festivita cinesi configurabili, divieto fino
2026-12-26T00:00:00+01:00 salvo revoca operator.

- Wrapper `fang-codewhale-budget plan|status`: mostra `cost_time`,
  avvisi su stderr, plan exit 3 se bloccato; `--at ISO` solo
  plan/status/simulate per test offline.
- Wrapper `run`: blocco pre-lancio exit 5 se divieto attivo o provider
  paid DeepSeek/OpenRouter-DeepSeek in peak. Override solo operator:
  `--allow-peak-cost`, `--operator-revokes-codewhale-ban`.
  Explore public free non bloccato dal peak, ma divieto CodeWhale si.
- Launcher desktop: status/dry-run avvisano senza eseguire CodeWhale;
  avvio reale bloccato exit 5. Override env solo operator:
  `FANGBRIDGE_ALLOW_PEAK=1`, `FANGBRIDGE_OPERATOR_REVOKE_BAN=1`.
- Hook TUI message_submit: appende avviso peak/divieto (soft, TUI gia
  aperta non viene uccisa).
- Dashboard/contract launcher: include `cost_time` read-only.

Limiti: festivita cinesi non auto-aggiornate (lista config vuota);
richiesta lunga a cavallo finestra puo essere tariffata dal provider
secondo regole sue; cap monetario esatto resta usage osservato.
Rollback: action=warn o enabled=false in config, revert commit Fase90.
