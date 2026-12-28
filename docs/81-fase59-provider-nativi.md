# Fase 59 — Provider nativi

## Default
- `deepseek-v4-pro` — invariato.

## Provider nativi attivi
| Provider | Modello | Tipo |
|---|---|---|
| nvidia | lightning | — |
| openrouter | (free) | public-only |
| zai | glm-4.6v-flash | paas (non coding/paid) |
| google | gemini-2.5-flash | — |

## Auth store
- Auth store configurato per tutti i provider.

## Backup
- Backup config **Fase59** creato.

## Smoke test
| Target | Risultato |
|---|---|
| zai429 | rate_limited |
| nvidia | OK |
| openrouter | OK |
| gemini | 200 |

## Policy
- Free: public-only trial.
- Emergenza: intervento manuale.
- Ripristino: rollback da backup.

## Esclusioni
- No segreti/push; pinning esclusa.
