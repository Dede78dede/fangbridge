# FangBridge ↔ DeepSeek TUI — Connection Map (v8.0.1)

## ✅ Active MCP Tools (15 verified)

| Server | Tools | Status |
|--------|-------|--------|
| fangbridge-memory | memory_search, memory_store | ✅ Round-trip verified |
| fangbridge-memory-thin | thin_memory_search, thin_memory_store | ✅ |
| fangbridge-hands | llm_gateway_call, llm_gateway_free_status, llm_gateway_rate_stats, llm_gateway_status, llm_gateway_stream | ⚠️ API key needed |
| fangbridge-sequential | sequential_run, compact_history | ✅ |
| fangbridge-roma | roma_run | ✅ 2.1s, 4 roles |
| fangbridge-mixture | mixture_run | ✅ 13.7s, 3 experts |
| fangbridge-distillation | distill_run | ✅ |
| fangbridge-debate | debate_run | ✅ 32s, 3 agents |
| fangbridge-autonomy | autonomy_check, autonomy_plan | ✅ |
| fangbridge-systemops | sys_health | ✅ |
| fangbridge-diag | fangbridge_diag, fangbridge_diag_network | ✅ |
| fangbridge-cross | cross_health | ✅ |
| fangbridge-engram-bridge | engram_search, engram_to_memory | ✅ |
| fangbridge-wikillm | wiki_search | ✅ |
| fangbridge-router-thin | classify | ✅ |
| fangbridge-optimizer | optimizer_budget_predict, optimizer_cache_stats | ✅ |
| fangbridge-plugin-mgr | plugin_call, plugin_list, plugin_register | ✅ |
| fangbridge-memory-sync | sync_publish, sync_status, sync_subscribe | ✅ |
| fangbridge-export | export_memory, export_config | ✅ NEW (v8.0.1) |

## ❌ Not Reachable from DeepSeek TUI

| Component | Reason |
|-----------|--------|
| WebUI (20 pages) | Separate process on :8080 |
| Textual TUI | Separate process (textual run) |
| Telegram Bot | Separate process (polling loop) |
| auto_fixer.py | Library only, no MCP wrapper |
| Code Agent (Jules) | Requires external API |

## 🔗 Chain Verification

- Memory: store → search — ✅ Round-trip (1.0 confidence)
- Pattern: sequential_run, roma_run, mixture_run — ✅ All return results
- Debate: 3-agent debate — ✅ 32s, verdict generated
- Gateway: llm_gateway_call — ⚠️ Needs valid API key (currently rate-limited)
- Compaction: compact_history — ✅ 5→3 messages compressed
- Export: export_memory, export_config — ✅ Created v8.0.1
