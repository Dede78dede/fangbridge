# 118 — vNext R0 crosswalk e R1 P0 policy/cache/dispatch

Data 2026-12-25. Pacchetto team parallelo analizzato su baseline vecchia
fangbridge main c2d4e54; progetto reale fangbridge master b6b5880,
Fasi59-90, roadmap117. Nessun CodeWhale usato (divieto fino 2026-12-26),
nessun push, pinning esclusa.

## R0 crosswalk
R0 baseline/governance -> roadmap117/component-state/cohesion implemented.
R1 security -> Fase93/96, P0 verificati e fix sotto.
R2 MCP/process/registry -> Fase93/94 shadow/opt-in, core-lite3 live.
R3 intent/routing/tool -> Fase82 discover, 83 cascade shadow, 85 quality.
R4 memory/storage -> Engram slim live, transcript/memory Fase93.
R5 gateway/provider/API -> free-pool/proxy shadow, Fase91 provider free.
R6 hook/resource/observability -> budget/peak/observability live, Fase94.
R7 Python/packaging/CI -> Fase96 qualita, suite/contract esistenti.
R8 E2E/hardening/release -> Fase92 eval, 94 standalone, 96 backup/maintenance.
Stati ammessi implemented/integrated/shadow/opt-in/blocked/excluded in
component-state/tool-catalog; gate operator/hardware/token/free/standalone
prevalgono su vNext. Full-access locale operator resta, profili controllato/
osservazione disponibili.

## R1 P0 verificati su HEAD reale
FB-P0-SEC-001 confermato: PolicyEnforcer senza PolicyEngine, policy None
permissiva write remota, unknown classificato read. Fix: PolicyEngine
iniettato, policy assente/malformata fail-closed, classify server+tool,
unknown deny remoto, local operator allow audit.
FB-P0-SEC-002 confermato: gate generale ma non ogni dispatch, fang_llm/
debate/recursive diretti. Fix: gate in call_server dopo pick tool prima
args/dispatch, gate fang_llm/fang_debate/fang_recursive; fang_orch gia gated.
FB-P0-CACHE-001 parziale: gate prima cache gia Fase61, ma cacheable denylist
e route precomputed intents vuoti. Fix: cache solo route reclassified con
intent espliciti safe-read; precomputed/unknown/write/external non cacheati.
Chiave trust/policy/registry version resta miglioramento Fase93.

Test tests/test_fase118_vnext_p0.py offline. Rollback revert commit.
