#!/usr/bin/env python3
"""
FangBridge Google OAuth Fix — Richiede TUTTI gli scope su un unico token.
Esegui da terminale: python3 ~/.deepseek/mcp-servers/auth_google.py
Si aprirà il browser per autorizzare tutte le API Google.
"""
import pickle, os

SCOPES = [
    'https://www.googleapis.com/auth/gmail.readonly',
    'https://www.googleapis.com/auth/drive.file',
    'https://www.googleapis.com/auth/calendar.readonly',
    'https://www.googleapis.com/auth/documents.readonly',
    'https://www.googleapis.com/auth/tasks',
]

CREDS_FILE = os.path.expanduser(
    '~/Scaricati/client_secret_2_508404475304-io5tb5jfkuu5vtih0rmdoks4j42b3si4.apps.googleusercontent.com.json'
)
TOKEN_FILE = os.path.expanduser('~/.deepseek/data/google_token.pickle')

def main():
    print("🔑 FangBridge Google OAuth — Setup completo")
    print(f"   Scope: Gmail + Drive + Calendar + Docs + Tasks")
    print()
    
    if not os.path.exists(CREDS_FILE):
        print(f"❌ Client secret non trovato: {CREDS_FILE}")
        print("   Scarica il JSON da Google Cloud Console → APIs & Services → Credentials")
        return
    
    # Delete old token
    if os.path.exists(TOKEN_FILE):
        os.remove(TOKEN_FILE)
        print("🗑️  Vecchio token eliminato")
    
    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
        
        flow = InstalledAppFlow.from_client_secrets_file(CREDS_FILE, SCOPES)
        creds = flow.run_local_server(port=0)
        
        with open(TOKEN_FILE, 'wb') as token:
            pickle.dump(creds, token)
        
        print(f"✅ Token salvato con TUTTI gli scope!")
        print(f"   File: {TOKEN_FILE}")
        print(f"   Scope: {', '.join(creds.scopes)}")
        print()
        print("Ora puoi testare:")
        print("  echo '...' | python3 fangbridge_google.py  → Gmail")
        print("  echo '...' | python3 fangbridge_google.py  → Tasks")
        print("  echo '...' | python3 fangbridge_google.py  → Drive")
        
    except ImportError:
        print("❌ Librerie mancanti. Installa con:")
        print("   sudo apt install python3-googleapi python3-google-auth python3-google-auth-oauthlib")
    except Exception as e:
        print(f"❌ Errore: {e}")

if __name__ == "__main__":
    main()
