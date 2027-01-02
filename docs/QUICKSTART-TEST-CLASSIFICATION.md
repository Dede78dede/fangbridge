# Fase95/S6 — classificazione dei test Quickstart

La suite Quickstart verifica i meccanismi pubblici in un checkout pulito senza assumere cataloghi macchina, dati storici o servizi residenti. I test unitari e le integrazioni locali hanno classificazioni distinte.

## Capability e retrieval

`tests/fixtures/capability-unit-only/` contiene esempi inventati e piccoli per provare costruzione del registry, ranking, policy, valutazione e serializzazione del report benchmark. Sono dati **solo di test**: non rappresentano il catalogo runtime, la classifica storica dei 99 server o evidenza di prestazioni reali.

`test_registry_counts_historical` e `test_run_benchmark_historical_gate` restano separati e vengono saltati se manca una delle fonti storiche pubbliche attese: `mcp-catalog.json` alla root oppure `docs/classifica-99-server.csv`. Il reason indica il rimedio: il data owner deve pubblicare le versioni pubbliche approvate. Non ricostruire la classifica dalla memoria e non copiare cataloghi privati.

## Fase55 low-RAM CLI

Lo smoke della CLI copia il programma in un checkout temporaneo e usa il catalogo sintetico del fixture. Verifica che il comando produca JSON valido e gestisca gli eseguibili presenti o assenti; non misura né afferma le prestazioni del catalogo o del checkout reale.

## Deployment locale

I controlli systemd e logrotate sono applicabili solo quando esistono unit utente FangBridge; altrimenti pytest mostra uno skip motivato. L’healthcheck delle porte è separato dai controlli MCP stdio e viene saltato se Engram non è disponibile su `127.0.0.1:7437`. La sync E2E richiede anche `FANG_ENGRAM_BRIDGE_FULL=1` e viene saltata prima di `memory_store` quando manca uno dei prerequisiti.

Dashboard, TUI bridge, TUI live e WebSocket sono listener persistenti, non server MCP stdio. La Quickstart pubblica non li avvia: i relativi test sono deployment-only e saltati con reason esplicita. Gli altri smoke MCP stdio bloccano socket, listener e processi figli nel subprocess; i soli comandi Git eventualmente richiesti da WikiLLM sono stubbed sotto HOME temporanea.

## Gateway: prove offline e profili opt-in

`tests/test_gateway_offline_contract.py` invoca direttamente il dispatcher JSON-RPC di `llm_gateway.py`, senza avviare `main()` o subprocess. Copre `tools/list`, lo status con `is_online()` deterministico, il free-status con quota book stub e l'errore diretto `-32601` per un tool sconosciuto. Il caricamento usa HOME temporanea e stub dei moduli opzionali dei segreti/log/metriche; i valori delle variabili credential-like sono sostituiti temporaneamente con placeholder sintetici. Il manifest lo classifica `critical`, ma il file resta fuori sia dal gate sia dalla coverage CI: il workflow corrente non lo seleziona. L'eccezione autorizzata è mantenuta esattamente in `tests/test_fase223_ci_safety.py::test_nightly_batches_quarantine`, che richiede che sia l'unico test `critical` fuori CI. Owner della decisione di scope: Andrea; un'eventuale inclusione futura richiede approvazione esplicita e aggiornamento coordinato di workflow, manifest e test dell'eccezione.

`tests/test_mcp_sweep_contracts.py` resta anch'esso fuori dalla selezione CI (gate e coverage); la documentazione non lo presenta come eseguito dalla CI. È classificato `behavior`, separato dal test gateway `critical` e dalla sua eccezione. Owner della decisione di scope: Andrea; un'eventuale inclusione futura richiede approvazione esplicita dopo la verifica di hermeticità e costo di esecuzione, con aggiornamento coordinato di workflow e manifest.

`tests/test_gateway_advanced.py::test_async_call_error_path` forza HOME temporanea, rimuove `TEST_API_KEY` soltanto nel contesto del test e fallisce se viene invocato `_sync_call`; `tests/test_import_gateway.py::test_async_call_mock` passa una chiave sintetica e sostituisce `_sync_call` con uno stub che verifica provider/prompt/chiave. Entrambi coprono la logica del gateway senza HTTP, anche se il processo pytest eredita credenziali.

Il profilo network è in `tests/network_integration/test_llm_gateway_smoke.py`: contiene tre smoke subprocess per `tools/list`, status e free-status. Restano marcati `slow` e sono skip espliciti nella suite standard. Ogni subprocess esegue `main()` e quindi il probe di avvio; la chiamata status esegue inoltre il probe esplicito del tool. Si eseguono solo con opt-in esplicito:

```bash
FANGBRIDGE_RUN_NETWORK_INTEGRATION=1 pytest -q tests/network_integration/test_llm_gateway_smoke.py
```

Il profilo provider è separato in `tests/provider_integration/test_llm_gateway_provider.py` e invia un prompt sintetico a Gemini. Richiede `GEMINI_API_KEY` e l'opt-in distinto:

```bash
FANGBRIDGE_RUN_PROVIDER_INTEGRATION=1 pytest -q tests/provider_integration/test_llm_gateway_provider.py
```

I test provider e network rimangono fuori dalla Quickstart standard quando le rispettive variabili opt-in non sono impostate. La Quickstart di bonifica esegue il comando completo con entrambe non impostate.

## MCP: mappa completa dello sweep offline

`tests/test_all_mcp_tools.py::ALL_TOOLS` nella base S6 contiene 81 coppie server/tool. La mappa seguente collega ciascuna coppia al contratto offline positivo o all’errore JSON-RPC esatto; il dispatcher non considera mai un envelope `error` come successo. Lo sweep non invia più chiamate vuote indistinte: i contratti usano argomenti validi e fixture deterministiche, oppure fissano l’esito d’errore documentato. L’unico caso della lista non eseguibile come MCP stdio è `fangbridge_dashboard/stato`, listener HTTP persistente, e resta uno skip mirato con owner e rimedio.

| # | Coppia del sweep | Contratto Quickstart |
|---:|---|---|
| 1 | `fangbridge_a2a/a2a_call` | `test_a2a_call_uses_synthetic_remote_result`: trasporto MCP sintetico e payload esatto. |
| 2 | `fangbridge_audit/audit_record` | `test_audit_record_uses_fixed_timestamp_and_temporary_database`: timestamp fissato e DB sotto HOME temporanea. |
| 3 | `fangbridge_auth/auth_create_key` | `test_auth_create_key_stubs_entropy_and_clock_under_temporary_home`: entropy e clock stub, payload esatto e DB temporaneo. |
| 4 | `fangbridge_balance_manager/balance_status` | `test_balance_status_is_stubbed_before_monitor_thread_starts`: thread inerte, RAM sintetica e stato/config esatti. |
| 5 | `fangbridge_balance_manager/balance_force` | `test_balance_force_uses_inert_monitor_and_exact_payload`: monitor inerte e RAM stub. |
| 6 | `fangbridge_chrome_manager/chrome_status` | `test_chrome_status_uses_synthetic_empty_process_inventory`: inventario vuoto e payload esatto. |
| 7 | `fangbridge_chrome_manager/chrome_stop` | `test_chrome_lifecycle_uses_synthetic_empty_inventory`: processo assente, esito `already_dead`. |
| 8 | `fangbridge_chrome_manager/chrome_restore` | Stesso test parametrizzato: processo assente, zero segnali e payload `not_running`. |
| 9 | `fangbridge_chrome_manager/chrome_kill` | Stesso test parametrizzato: processo assente e nota esatta sul ripristino sessione. |
| 10 | `fangbridge_chrome_manager/chrome_auto` | Stesso test parametrizzato: RAM 1000 MB e decisione esatta `keep`. |
| 11 | `fangbridge_circuit_breaker/breaker_check` | `test_historic_callsite_has_exact_expected_rpc_error`: `-32602`, `name required string`. |
| 12 | `fangbridge_cli_orchestrator/cli_detect` | `test_cli_detect_uses_exact_synthetic_which_results`: risultati `which` controllati. |
| 13 | `fangbridge_cli_orchestrator/cli_invoke` | `test_cli_invoke_returns_exact_unknown_tool_payload_without_subprocess`: nome sintetico sconosciuto, nessun subprocess. |
| 14 | `fangbridge_code/code_parse` | `test_code_parse_returns_exact_synthetic_structure` in `test_all_mcp_tools.py`: file, funzioni, classi e righe esatti. |
| 15 | `fangbridge_code_agent/code_review` | `test_code_review_uses_exact_local_gate_fixture_without_ai`: fixture Python, gate deterministici, `include_ai=false`. |
| 16 | `fangbridge_code_quality/quality_complexity` | `test_quality_complexity_returns_exact_synthetic_score` in `test_all_mcp_tools.py`: score e indicatori esatti. |
| 17 | `fangbridge_consciousness/consciousness_start` | `test_consciousness_start_uses_stubbed_service_and_inert_thread`: thread inerte, nessun loop avviato. |
| 18 | `fangbridge_consciousness/consciousness_stop` | `test_consciousness_inactive_branches_are_exact`: payload esatto per servizio non avviato. |
| 19 | `fangbridge_consciousness/consciousness_status` | Stesso test parametrizzato: stato inattivo esatto. |
| 20 | `fangbridge_consciousness/consciousness_pulse` | `test_consciousness_pulse_is_an_exact_rpc_error_not_success`: `-32000`, `Consciousness not running`. |
| 21 | `fangbridge_contract/reflective_loop` | `test_legacy_reflective_loop_name_returns_exact_unknown_tool_error`: `-32601` e messaggio esatto. |
| 22 | `fangbridge_cross/cross_inject` | `test_cross_inject_dispatch_uses_synthetic_memory_context`: argomento e risultato stub verificati. |
| 23 | `fangbridge_cross_level/cross_pipeline` | `test_cross_pipeline_dispatch_uses_synthetic_pipeline_result`: dispatcher e payload sintetici esatti. |
| 24 | `fangbridge_dashboard/stato` | Skip solo qui: listener HTTP statico sulla porta 4203, non MCP stdio. Owner: Andrea; rimedio: fixture HTTP/deployment separata e approvata. |
| 25 | `fangbridge_dbus_bridge/dbus_event` | `test_dbus_event_uses_fixed_clock_and_fast_path`: evento sintetico, clock fissato, percorso rapido. |
| 26 | `fangbridge_doctor/doctor` | `test_doctor_returns_exact_report_with_synthetic_host_probes`: report e probe host stub. |
| 27 | `fangbridge_edge_mode/edge_detect` | `test_edge_detect_returns_exact_synthetic_profile`: profilo e RAM sintetici. |
| 28 | `fangbridge_edge_mode/edge_apply` | `test_edge_apply_returns_exact_standard_profile_with_stubbed_ram`: profilo valido e RAM stub. |
| 29 | `fangbridge_engram_bridge/engram_to_memory` | `test_engram_legacy_names_are_exact_rpc_errors_*`: `-32601` e messaggio esatto in modalità slim/full. |
| 30 | `fangbridge_engram_bridge/engram_bidirectional` | Stesso test parametrizzato: `-32601` esatto in entrambe le modalità. |
| 31 | `fangbridge_engram_bridge/engram_sync` | `test_engram_sync_uses_synthetic_helpers_in_full_mode`: entrambi gli helper stub e payload esatto. |
| 32 | `fangbridge_engram_bridge/engram_search` | `test_engram_search_uses_synthetic_local_result`: risultato locale sintetico e argomenti verificati. |
| 33 | `fangbridge_epistemic/epistemic_check` | `test_epistemic_check_returns_exact_synthetic_decision` in `test_all_mcp_tools.py`: decisione sintetica esatta. |
| 34 | `fangbridge_error_boundary/error_health` | `test_error_health_uses_synthetic_system_metrics`: metriche e stato sintetici esatti. |
| 35 | `fangbridge_error_boundary/error_can_proceed` | `test_error_can_proceed_uses_synthetic_pressure_result`: pressione sintetica e azione esatte. |
| 36 | `fangbridge_error_boundary/error_emergency` | `test_error_emergency_stubs_cleanup_and_post_cleanup_metrics`: cleanup stub e risultato post-cleanup esatto. |
| 37 | `fangbridge_fireforget/fire_dispatch` | `test_fire_dispatch_uses_synthetic_dispatch_result`: destinazione sintetica e payload verificato. |
| 38 | `fangbridge_hands/llm_gateway_call` | `test_hands_llm_gateway_call_uses_local_identity_route`: route identità locale; gateway/provider e probe rete falliscono se chiamati. |
| 39 | `fangbridge_hotreload/hotreload_server` | `test_hotreload_missing_server_returns_exact_local_error`: server sintetico assente e messaggio esatto. |
| 40 | `fangbridge_memory/memory_store` | `test_memory_store_and_retrieve_use_only_temporary_home`: round-trip confinato alla HOME temporanea. |
| 41 | `fangbridge_memory_thin/memory_store` | `test_memory_thin_wrapper_uses_fake_before_module_import`: backend falso predisposto prima dell’import. |
| 42 | `fangbridge_optimizer/optimizer_cache_stats` | `test_optimizer_cache_stats_returns_exact_fresh_cache_payload`: cache nuova e contatori esatti a zero. |
| 43 | `fangbridge_optimizer/optimizer_budget_predict` | `test_optimizer_budget_predict_uses_synthetic_gemini_quota`: quota stub e provider verificato. |
| 44 | `fangbridge_optimizer/optimizer_context_inject` | `test_optimizer_context_inject_stubs_memory_search`: risposta memoria sintetica e richiesta esatta. |
| 45 | `fangbridge_orchestrator/orchestrate` | `test_orchestrate_uses_empty_task_fixture_and_frozen_clock`: task list sintetica vuota e clock fissato. |
| 46 | `fangbridge_orchestrator/orchestrate_status` | `test_orchestrate_status_is_exact_unknown_rpc_error`: `-32601`, `Unknown`. |
| 47 | `fangbridge_orchestrator_manager/orch_warm` | `test_historic_callsite_has_exact_expected_rpc_error`: `-32602`, `name required string`. |
| 48 | `fangbridge_os/os_network_status` | `test_os_network_status_dispatch_uses_synthetic_result`: probe di rete sostituito da fixture. |
| 49 | `fangbridge_os/os_backup_trigger` | `test_os_backup_trigger_returns_exact_absent_script_result`: esito esatto per script non presente. |
| 50 | `fangbridge_os/os_notify` | `test_os_notify_stubs_desktop_process`: argv sintetici esatti, nessuna notifica reale. |
| 51 | `fangbridge_planner/planner_plan` | `test_planner_plan_uses_synthetic_gateway_response`: risposta gateway finta, provider non invocato. |
| 52 | `fangbridge_policy/policy_check` | `test_policy_check` in `test_batch1.py`: argomenti espliciti e risposta esatta per policy assente in HOME temporanea. |
| 53 | `fangbridge_pr_automation/pr_create` | `test_pr_create_dispatch_uses_synthetic_gh_result`: Git e `gh` stub, argomenti e payload esatti. |
| 54 | `fangbridge_predictive/predictive_scan` | `test_predictive_probes_use_synthetic_host_fixtures`: fixture `df`/`free`, glob vuoto e cronologia temporanea. |
| 55 | `fangbridge_predictive/predictive_disk` | Stesso test parametrizzato: percentuale, trend e alert esatti su `df` sintetico. |
| 56 | `fangbridge_predictive/predictive_ram` | Stesso test parametrizzato: percentuale RAM e alert esatti su `free` sintetico. |
| 57 | `fangbridge_predictive/predictive_logs` | Stesso test parametrizzato: glob vuoto e report log esatto. |
| 58 | `fangbridge_predictive/causal_trace` | `test_causal_trace_stubs_memory_subprocess_and_checks_request`: dispatch memoria sintetico con request esatta. |
| 59 | `fangbridge_prompt_optimizer/prompt_optimize` | `test_prompt_optimize_uses_local_heuristic`: euristica locale e payload/costo esatti. |
| 60 | `fangbridge_rate_limiter/rate_check` | `test_rate_check_returns_exact_first_request_quota`: IP fixture e quota iniziale esatta. |
| 61 | `fangbridge_rate_limiter/rate_stats` | `test_rate_stats_uses_fresh_synthetic_limiter`: limiter sintetico e contatori esatti. |
| 62 | `fangbridge_router_thin/classify` | `test_classify_uses_exact_synthetic_router_result`: router async stub e query verificata. |
| 63 | `fangbridge_sandbox/sandbox_create` | `test_sandbox_create_list_destroy_cycle_uses_temporary_home`: lifecycle sotto HOME temporanea. |
| 64 | `fangbridge_sandbox/sandbox_execute` | `test_sandbox_lifecycle_uses_temporary_home_and_removes_sandbox`: `run_bounded` stub, output/timeout esatti e directory rimossa. |
| 65 | `fangbridge_security_scan/security_secrets` | `test_security_secrets_scans_synthetic_code`: fixture sintetica e finding/masking verificati. |
| 66 | `fangbridge_sentinel/sentinel_scan` | `test_sentinel_scan_uses_synthetic_read_only_scan`: scansione locale sostituita da fixture. |
| 67 | `fangbridge_sentinel/sentinel_report` | `test_sentinel_tools_use_synthetic_probes_and_safe_branches[report]`: probe servizi/rete stub e payload esatto. |
| 68 | `fangbridge_sentinel/sentinel_network_recover` | Stesso test parametrizzato: piano esatto `gated_inert`, nessun restart. |
| 69 | `fangbridge_sentinel/sentinel_backup` | Stesso test parametrizzato: backup sintetico, nessuna scrittura. |
| 70 | `fangbridge_sentinel/sentinel_rollback` | Stesso test parametrizzato: piano `gated_inert`, nessuna sovrascrittura. |
| 71 | `fangbridge_sentinel/sentinel_autosave` | Stesso test parametrizzato: backup sintetico. |
| 72 | `fangbridge_sentinel/sentinel_autorestore` | Stesso test parametrizzato: stato sano e nessun restore eseguito. |
| 73 | `fangbridge_sequential/sequential_run` | `test_sequential_run_uses_synthetic_chain_and_exact_payload`: chain stub e query sintetica verificata. |
| 74 | `fangbridge_session/save_observation` | `test_save_observation_uses_synthetic_engram_dispatch`: dispatch Engram stub e chiamata verificata. |
| 75 | `fangbridge_snapshot/snapshot_take` | `test_snapshot_take_dispatch_uses_synthetic_snapshot`: payload snapshot sostituito con fixture esatta. |
| 76 | `fangbridge_snapshot/snapshot_list` | `test_snapshot_lists_synthetic_fixture_with_limit`: fixture JSON sotto HOME temporanea e lista esatta. |
| 77 | `fangbridge_ssh_remote/ssh_bash` | `test_ssh_bash_dispatch_uses_synthetic_transport_result`: trasporto stub e stdout/stderr/codice verificati. |
| 78 | `fangbridge_telegram_gateway/telegram_send` | `test_telegram_send_without_credentials_is_exact_offline_outcome`: esito `not configured`, senza credenziali. |
| 79 | `fangbridge_unified/stato` | `test_unified_state_uses_stubbed_local_probe_results`: 14 probe sintetici e payload esatto. |
| 80 | `fangbridge_unified_search/unified_search` | `test_unified_search_uses_synthetic_local_layers_and_fixed_clock`: layer sintetici, timestamp fisso e risultato fuso esatto. |
| 81 | `fangbridge_writer/code_generate` | `test_code_generate_uses_synthetic_gateway_and_exact_output`: gateway subprocess stub; nessuna chiamata provider. |

Gli errori JSON-RPC sono verificati come envelope completi, separati dagli errori tool-level nel testo di `result`. `tests/test_all_mcp_tools.py` conserva ora l’inventario unico delle 81 coppie e il solo skip `fangbridge_dashboard/stato`; non esiste più uno skip globale per `test_tool_responds`. I test di provider e network dei singoli server restano nei profili opt-in distinti e non vengono eseguiti dalla Quickstart standard.

`tests/test_mcp_management.py::test_historical_deployment_catalog_has_active_count_and_disabled_explanations` è skip esplicito: il catalogo installato originario è host-local e non versionato nel checkout pubblico. Owner: manutentore del repository; rimedio: pubblicare una fixture di catalogo sanitizzata e versionata con le spiegazioni dei server disabilitati. Gli altri contratti di management verificano fixture pubbliche o risposte JSON-RPC sotto HOME temporanea.

`tests/test_batch2.py` mantiene gli smoke offline positivi e il rifiuto del bus D-Bus non valido; il percorso positivo `dbus_call` usa un eseguibile `busctl` stub nella directory temporanea, non un bus reale. `tests/test_critical.py` verifica il lifecycle sandbox attraverso il dispatch MCP con HOME temporanea e `run_bounded` stub: il codice fixture è solo `print('hello')`, l’output è sintetico e la directory viene rimossa dopo destroy. Non prova isolamento di sicurezza né avvia processi di sandbox o deployment. Predictive usa dati temporanei e stub locali delle interrogazioni di sistema.

I test Engram legacy in `test_engram_85.py`, `test_engram_final*.py`, `test_engram_full_85.py`, `test_engram_more.py`, `test_benchmark_suite.py` e `test_property_extended.py` che possono invocare `/home/linuxbrew/.linuxbrew/bin/engram` richiedono insieme `FANGBRIDGE_RUN_NETWORK_INTEGRATION=1` e `FANG_ENGRAM_BRIDGE_FULL=1`; gli assert di sola interfaccia restano attivi. Il Quickstart lascia entrambi non impostati. `test_coverage_push.py`, `test_engram_tui_integration.py` e `test_engram_deep.py` usano invece shim/fake subprocess sintetici.

`tests/test_mcp_full_coverage.py` compila in memoria le sorgenti MCP pubbliche e invia solo `tools/list` ai server stdio determinati dalla matrice/catalogo pubblici. Il classificatore riconosce `handle_request`/`run_legacy_loop`, quindi `fangbridge_evo` è stdio. Il probe di avvio OpenFang riceve una risposta sintetica; nessuna rete è contattata. Le risposte sono validate come envelope JSON-RPC e i tool di mutazione/provider/rete non vengono eseguiti. `tests/test_code_quality.py` verifica inoltre che le sorgenti abilitate esistano, controlla nomi tool duplicati e importa i moduli `src/fangbridge` in subprocess con HOME temporanea e guard anti-rete/processo/listener/thread.

I vecchi smoke dipendenti da deployment non versionati in `~/.deepseek/mcp-servers` restano skip espliciti, non successi MCP. Owner: manutentore del repository; rimedio: sostituirli con fixture pubbliche hermetiche o con un profilo opt-in isolato. `test_mcp_server_coverage.py` resta classificato separatamente perché il suo import smoke storico sopprime eccezioni; i contratti strict sui server pubblici compilati sono mantenuti in `test_mcp_full_coverage.py`.

## Generator: ambito della prova

`mcp_generate` è coperto da un caso positivo sintetico. `mcp_scaffold` è verificato da `tests/test_batch2.py::test_mcp_generator_scaffold_compiles_and_handles_offline_requests`: il server generato viene compilato e la fixture controlla il rifiuto di rate limit, `tools/list` e la risposta JSON-RPC di status esatta. `code_generate` usa un gateway stub nel contratto MCP offline; il test provider preesistente resta separato e opt-in.

## Report pytest

Usare `pytest -rxX` per mostrare motivi di skip e xfail. Nessun XPASS deve restare silenzioso. Uno skip storico o deployment deve riportare la dipendenza assente e l’owner/rimedio; gli smoke sintetici non devono essere citati come benchmark storico.
