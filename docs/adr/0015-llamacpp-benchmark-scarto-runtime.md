# 0015 — llama.cpp benchmark: scarto runtime, artefatto offline

- Stato: Accettato
- Data: 2026-12-22
- Origine: roadmap report 51 (Fase 46), approvata da operator

## Contesto

Fase 46 chiedeva benchmark micro-task llama.cpp contro Ollama su
local-host: promozione solo se batte Ollama in accuratezza/RAM/latenza,
altrimenti scarto. Condizioni reali: RAM 3,4 GiB, disponibile
~245-313 MB (Chrome operator attivo), swap pieno, CPU Pentium N4200
senza AVX (backend SSE4.2). llama.cpp Debian 8681 presente in
`/usr/bin` (ma `/usr/local/bin/llama-cli` rotto precede in PATH);
Ollama 0.24.0 con modelli piccoli esistenti; confronto a stessi
pesi possibile via blob GGUF Ollama (`qwen2.5:0.5b` Q4_K_M),
zero download. GGUF 1.5B in repo (941 MB) troppo pesante per la
RAM disponibile.

## Decisione

Benchmark eseguito con gate dichiarato prima (8 micro-task
sintetici, temp 0, ctx 512): entrambi 8/8, accuratezza llama
>= 7/8 e >= Ollama, mediana warm <= 5 s e sotto Ollama, picco
RAM sotto requisito Ollama. Esito misurato: Ollama 0/8 (rifiuto
memory-guard, 379,7 MiB richiesti vs 284,3 disponibili); llama.cpp
8/8 eseguiti ma 5/8 corretti, mediana warm 16,99 s/task, picco
RSS 206 MB. Gate non passato: **nessuna integrazione runtime**
(niente demone, MCP, profilo o trigger llama.cpp). Restano
dataset, runner stdlib offline e test del gate come artefatto
riproducibile (`evals/llamacpp_*`, `scripts/fang-llamacpp-bench`).

## Conseguenze

Un solo runtime locale resta Ollama (demone di sistema esistente),
con il limite noto che sotto pressione RAM si rifiuta: comportamento
protettivo, non un difetto da aggirare con un secondo runtime
lento e inaccurato a 0,5B. I micro-task deterministici restano a
regole/verificatori FangBridge; quelli semantici a provider API.
Rollback: revert commit Fase 46, nessun config toccato.

## Conferma / riapertura

Riapertura solo con evidenza nuova sullo stesso dataset/gate:
RAM disponibile >= ~1 GB con entrambi i runtime eseguiti a stessi
pesi, oppure modello che su local-host misuri accuratezza >= 7/8 e
mediana warm <= 5 s/task. Finestra dedicata/Chrome chiuso o
macchina esterna per il GGUF 1.5B. Report docs/66.

Addendum stessa notte: post-riavvio con RAM disponibile
~1.947 MB la riprova completa entrambi i runtime e' stata
eseguita subito: Ollama 8/8, 3/8 corretti, mediana warm 4,71 s;
llama.cpp 8/8, 5/8, mediana 10,28 s a 2 thread e 6,37 s a
4 thread (controllo equita'), picco RSS 452 MB. Gate non passato
su accuratezza e latenza anche a RAM libera: scarto confermato,
riapertura solo con modello piu' capace sopra soglie misurate.
