#!/bin/bash
# FangBridge Phase 1 - OAuth2 + Firestore ONE SHOT
# Usage: export GOOGLE_CLIENT_ID='...' GOOGLE_CLIENT_SECRET='...' && bash phase1.sh
set -e

if [[ "$GOOGLE_CLIENT_ID" == *"YOUR_CLIENT_ID"* ]] || [[ -z "$GOOGLE_CLIENT_ID" ]]; then
    echo "Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET first"
    exit 1
fi

echo "=== Generating OAuth2 Token (Gmail+Calendar+Tasks+Drive) ==="
python3 ~/.deepseek/mcp-servers/oauth2_token.py

echo ""
echo "=== Check Firestore ==="
TOKEN=$(grep GOOGLE_CLOUD_KEY ~/.openfang/.env 2>/dev/null | cut -d'"' -f2)
if [[ -n "$TOKEN" ]]; then
    python3 -c "
import json, urllib.request
with open('$HOME/.deepseek/firebase-service-account.json') as f: sa=json.load(f)
req=urllib.request.Request(f'https://firestore.googleapis.com/v1/projects/{sa[\"project_id\"]}/databases',
    headers={'Authorization':f'Bearer {__import__(\"os\").environ.get(\"GOOGLE_CLOUD_KEY\",\"$TOKEN\")}'})
try:
    with urllib.request.urlopen(req,timeout=10) as r:
        dbs=json.loads(r.read().decode()).get('databases',[])
        for db in dbs:
            t=db.get('type','?')
            print(f'  Database: {t}')
            if t=='DATASTORE_MODE': print('  -> Go to https://console.cloud.google.com/firestore -> Delete -> Create Native eur3')
            elif t=='FIRESTORE_NATIVE': print('  ✅ Native mode active!')
except Exception as e: print(f'  Error: {e}')
"
fi
echo "Done."
