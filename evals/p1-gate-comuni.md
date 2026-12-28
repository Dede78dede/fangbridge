# Gate comuni P1

Pre-flight: pin+hash, licenza, classe dati, env senza segreti, baseline.
Canary SECRET sintetica: zero egress/log/indice.
Egress: host attesi dichiarati prima; host imprevisto = kill.
Misure: tools/list token stimati, RSS idle/picco, latenza, successo vs baseline.
Rollback: un comando rimuove processo/config/cache; nessuna migrazione dati.
Budget proposti (decide operator): residente RSS<=150MB, schema netto non crescente;
profili separati on-demand RSS picco dichiarato per candidato nel doc98.
