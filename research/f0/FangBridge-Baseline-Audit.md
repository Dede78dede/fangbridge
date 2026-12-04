# FangBridge — Baseline Audit (F0)

> Generato: 2026-12-04T02:48:00Z · Baseline commit: afc2056f31bc7995ace63ab99febeb1e9eb586b9
> Metodo: evidence-class (SOURCE_OBSERVED / TEST_OBSERVED / RUNTIME_MEASURED / DOCUMENTATION_CLAIM / INFERRED / UNKNOWN)

## 1. Baseline Git
- HEAD: afc2056f31bc7995ace63ab99febeb1e9eb586b9 (SOURCE_OBSERVED)
- Tag: f0-baseline (creato, recuperabile)
- Working tree: pulito; nessun rewrite della storia.

## 2. Inventario repository
- File versionati: 280 (SOURCE_OBSERVED)
- mcp-servers/*.py: 186 — py_compile 186/186 OK, 0 fail (TEST_OBSERVED)

## 3. Core MCP (9) — entrypoint verificati
Tutti i 9 core hanno entrypoint risolti e presenti (SOURCE_OBSERVED + RUNTIME_MEASURED):
- meta-router (12 tool), llm-gateway, Engram, sys-core, codebase-memory,
  credentials, autonomy, metaorch, claw-dbus.
- Engram: bridge Python + eseguibile esterno `/home/linuxbrew/.linuxbrew/bin/engram`.
- codebase-memory: binario ELF `/home/utente/.local/bin/codebase-memory-mcp serve` (sorgente fuori repo).

## 4. Specialist registry
- 138 specialisti nel registry (SOURCE_OBSERVED); 137 con tools/list verificata in audit precedente (RUNTIME_MEASURED).
- Conteggi 9/138/480 sono DOCUMENTATION_CLAIM finché la riconciliazione F2-04 non è completata.

## 5. Meta-Router e orchestrazione
- 12 tool pubblici: fang_call, fang_pipe, fang_debate, fang_help, fang_status, fang_skills, fang_health, fang_errors, fang_recursive, fang_orch, fang_auto_orchestrate, fang_servers
- 18 categorie intent.
- 20 moduli orchestratori integrati via fang_orch (import, senza duplicazione); .py preservati su disco.

## 6. Hook lifecycle
- Eventi bindati: message_submit, tool_call_before, turn_end, on_error, subagent_spawn, subagent_complete, turn_end
- message_submit inline e bounded; health_refresh background; gate fail-closed su exec_shell.

## 7. Baseline prestazionale (N4200, RUNTIME_MEASURED)
- CPU: 4 core Intel Pentium N4200 @ 1.10GHz
- Mem: 3.3GiB total; Committed_AS 14.1GB vs CommitLimit 7.3GB (overcommit alto)
- Swap: 5.3GiB total (zram + /swap.img)
- Vincolo rispettato: no Docker/Playwright/Chromium/torch/SageMath/Lean.

## 8. Open questions (per F2-F3)
- Riconciliazione definitiva 9 core / 138 specialisti / 480 tool (F2-04).
- Thread-safety dei 20 orchestratori in-process (F2-10).
- Schema SQLite memory.db e migrazioni (F3-02).
- max_depth di fang_recursive non applicato (R-12, F2-13).

## 9. Segreti
- Nessun segreto nei deliverable: env registrati solo come key names, mai valori.
- Runtime config e dati personali fuori dal repository.

## 10. Test suite e preflight (TEST_OBSERVED)

**test_fangbridge.py**: PASS=16 FAIL=2 SKIP=1
- 8/9 core con handshake OK (meta-router 12 tool, llm-gateway 6, sys-core 8, Engram 7, credentials 5, autonomy 2, metaorch 3, claw-dbus 3).
- FAIL #1 "path e sintassi (117 errata)": falso positivo — py_compile dà 186/186 OK. Il check va corretto (F6).
- FAIL #2 "codebase-memory: file non trovato serve": il test non gestisce la forma command+args. Va corretto (F6).
- SKIP "chiamata reale keyless": rete bloccata dal sandbox (atteso).

**preflight_fangbridge.py**: FAIL=2 WARN=2 PASS=9
- FAIL: FangBridge2API :4201 giù (noto); Ollama :11434 riportato giù sotto sandbox (da riverificare).
- WARN: Syncthing :8384 e Ngrok :4040 giù (noti).
