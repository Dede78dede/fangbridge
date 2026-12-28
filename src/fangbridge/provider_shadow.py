"""Provider free/trial shadow PUBLIC: adapter/eval, mai live default.

Registrazioni e chiavi sono di operator; qui solo nomi env e metadati.
Malibu non-TEE e Kilo/Pollinations con caveat training/cache: mai
INTERNAL/SECRET/PII, Kilo/Pollinations solo PUBLIC pubblicabile.
Transport iniettabile per mock; live solo CLI esplicita.
"""
from __future__ import annotations
import json, os, time, urllib.request
from pathlib import Path
from typing import Any, Callable
PROVIDERS: dict[str, dict[str, Any]] = {
 "inferway":{"base_url":"https://api.inferway.ai/v1","model":"qwen/qwen4-35b-a3b-uncensored",
  "api_key_env":"INFERWAY_API_KEY","quota_tpd":1500000,"reset":"00:00 UTC",
  "privacy":"claim in-memory/ZDR self-hosted, metadata<=90d, emergency ZDR non verificata",
  "registration":"signup inferway.ai; Console API Keys; Free tier only; chiave dedicata"},
 "malibu":{"base_url":"https://api.malibu.tech/v1","model":"glm-5.3-flash-uncensored",
  "api_key_env":"MALIBU_API_KEY","quota_tpd":1000000,"reset":"UTC midnight",
  "privacy":"free pool community Mac NON TEE, prompt RAM host, cache~12h log~14d",
  "registration":"console keys; GitHub/Google; allowlist modello free; budget zero"},
 "baseten":{"base_url":"https://inference.baseten.co/v1","model":"deepseek-ai/DeepSeek-V4-Flash-0731",
  "api_key_env":"BASETEN_API_KEY","quota_tpd":None,"reset":"crediti workspace, importo da console operator",
  "privacy":"Model APIs ZDR dichiarata docs Baseten; PUBLIC only finche termini account non riverificati",
  "registration":"signup operator; Model APIs only; mai dedicated/training; budget Enforce da confermare console"},
 "munito":{"base_url":"https://api.eu.munito.ai/inference/v1","model":"deepseek-ai/deepseek-v4.1-flash-1017",
  "api_key_env":"MUNITO_API_KEY","quota_tpd":1000000,"reset":"00:00 UTC",
  "privacy":"EU host, ZDR default/no training dichiarati; free spare capacity 429/503",
  "registration":"account operator console Munito; email+telefono verificati; nessuna carta; chiave Inference only",
  "registration_url":"https://console.munito.ai/keys","data_scope":"public","cost":"free"},
 "regolo":{"base_url":"https://api.regolo.ai/v1","model":"Llama-3.3-70B-Instruct",
  "api_key_env":"REGOLO_API_KEY","quota_tpd":1000000,"reset":"trial 30 giorni; quota console da verificare",
  "privacy":"Italia/EU ZDR RAM-only/no training dichiarati; trial, mai INTERNAL finche DPA/gate non verificati",
  "registration":"account operator dashboard Regolo; trial 30gg no carta; Virtual Key scope minimo/spending limit se disponibile",
  "registration_url":"https://dashboard.regolo.ai/api-keys","data_scope":"public","cost":"trial","trial_days":30},
 "kilo":{"base_url":"https://ai-gateway.kilo.ai/api/v1","model":"recursive/flint-v1.1:free",
  "api_key_env":None,"quota_tpd":None,"reset":"200 req/ora/IP anonimo dichiarato; catalogo ruota",
  "privacy":"upstream puo loggare/usare prompt per miglioramento/training; solo PUBLIC pubblicabile, mai Auto Free in eval",
  "registration":"nessuna; anonimo solo modello :free pinnato",
  "registration_url":"https://kilo.ai/docs/gateway/models-and-providers","data_scope":"public_publishable","cost":"free"},
 "pollinations":{"base_url":"https://text.pollinations.ai","chat_path":"/openai","model":"openai-fast",
  "api_key_env":None,"quota_tpd":None,"reset":"100 risposte/giorno/IP, 1 ogni 45s, reset 00:00 UTC",
  "privacy":"Classic anonimo; cache/provider community fuori controllo; solo PUBLIC pubblicabile, mai x402/pagato",
  "registration":"nessuna; Classic anonimo per task lenti notturni",
  "registration_url":"https://github.com/pollinations/pollinations/blob/master/APIDOCS.md","data_scope":"public_publishable","cost":"free"},
 "blockrun":{"base_url":"https://blockrun.ai/api/v1","model":"nvidia/nemotron-3.5-lightning",
  "api_key_env":None,"quota_tpd":None,"reset":"10 req/min + 100/ora/IP anonimo, body<=128KB",
  "privacy":"host free puo usare prompt per migliorare servizio; failover cambia modello, registrare effettivo",
  "registration":"nessuna; anonimo solo modelli free, mai x402/pagato",
  "registration_url":"https://blockrun.ai/free-deepseek","data_scope":"public_publishable","cost":"free"},
 "freeinference":{"base_url":"https://freeinference.org/v1","model":"glm-5.3-flash",
  "api_key_env":"FREEINFERENCE_API_KEY","quota_tpd":None,"reset":"quota giornaliera non pubblicata reset 00:00 UTC, review manuale non-Harvard possibile",
  "privacy":"prompt/risposte loggabili per ricerca, anonimizzati pubblicabili",
  "registration":"account operator email no carta; stop se carta/review inaccettabile",
  "registration_url":"https://freeinference.org","data_scope":"public_publishable","cost":"free"},
 "zhipu-bigmodel":{"base_url":"https://open.bigmodel.cn/api/paas/v4","model":"glm-4.7-flash",
  "api_key_env":"ZHIPU_BIGMODEL_API_KEY","quota_tpd":None,"reset":"Flash free permanente, concorrenza bassa ~1",
  "privacy":"dati in Cina, no-training non verificato ufficiale",
  "registration":"signup operator telefono +39; STOP se real-name/carta/documenti",
  "registration_url":"https://open.bigmodel.cn/","data_scope":"public_publishable","cost":"free"},
 "merkium":{"base_url":"https://chat.merkium.nl/api/v1","model":"charon-1.2",
  "api_key_env":"MERKIUM_API_KEY","quota_tpd":None,"reset":"30 RPM/chiave spacing>=2s",
  "privacy":"no-training dichiarato, operatore individuale Azzorre PT, inferenza EU/USA",
  "registration":"account operator no carta, chiave Console API",
  "registration_url":"https://chat.merkium.nl","data_scope":"public_publishable","cost":"free"},
 "raon":{"base_url":"https://raon-api.krafton.ai/v1","model":"raon-1-mini",
  "api_key_env":"RAON_API_KEY","quota_tpd":None,"reset":"free a tempo, limiti solo console",
  "privacy":"free-use training salvo opt-out preventivo",
  "registration":"social login operator, OPT-OUT training prima del primo prompt, no carta stop se richiesta",
  "registration_url":"https://raon-console.krafton.ai/","data_scope":"public_publishable","cost":"free"},
 "opentyphoon":{"base_url":"https://api.opentyphoon.ai/v1","model":"typhoon-v2.5-30b-a3b-instruct",
  "api_key_env":"OPENTYPHOON_API_KEY","quota_tpd":None,"reset":"5 req/s, 200 RPM/modello, no cap giornaliero pubblicato",
  "privacy":"usage data per migliorare modello/API",
  "registration":"account operator email, confermare no carta al signup",
  "registration_url":"https://playground.opentyphoon.ai/api-key","data_scope":"public_publishable","cost":"free"},
 "plugsky":{"base_url":"https://api.plugsky.com/v1","model":"plugsky-lite",
  "api_key_env":"PLUGSKY_API_KEY","quota_tpd":50000,"reset":"100 req + 50k token/giorno, 30 RPM, 32k in/2k out",
  "privacy":"no-training dichiarato, failover sub-processor puo loggare, sottostante opaco",
  "registration":"account operator email no carta, chiave dashboard",
  "registration_url":"https://plugsky.com/docs/quickstart","data_scope":"public_publishable","cost":"free"},
 "mixlayer":{"base_url":"https://mixlayer.ai/v1","model":"qwen/qwen3.5-4b-free",
  "api_key_env":"MIXLAYER_API_KEY","quota_tpd":None,"reset":"RPM/TPM non pubblicati, header runtime",
  "privacy":"ZDR/no-training default dichiarati",
  "registration":"account operator, stop se carta richiesta, chiave console",
  "registration_url":"https://console.mixlayer.com/app/api-keys","data_scope":"public_publishable","cost":"free"},
 "agnes":{"base_url":"https://apihub.agnes-ai.com/v1","model":"agnes-3.0-flash",
  "api_key_env":"AGNES_API_KEY","quota_tpd":None,"reset":"Flash $0 promo fino 2026-12-31, RPM non pubblicato",
  "privacy":"free training/miglioramento salvo opt-out, mai modelli Pro paid",
  "registration":"account operator platform, opt-out, verifica bill $0, stop se carta",
  "registration_url":"https://platform.agnes-ai.com/","data_scope":"public_publishable","cost":"free"},
 "novai":{"base_url":"https://aiapi-pro.com/v1","model":"glm-4.7-flash",
  "api_key_env":"NOVAI_API_KEY","quota_tpd":None,"reset":"10 chiamate free/giorno, 5 RPM, $2 una tantum 14g non usare paid",
  "privacy":"no-training dichiarato, gateway HK upstream Cina",
  "registration":"account operator email no carta",
  "registration_url":"https://aiapi-pro.com/register","data_scope":"public_publishable","cost":"free"},
 "freelm":{"base_url":"http://127.0.0.1:4000/v1","model":"auto","api_key_env":"FREELM_SERVER_KEY",
  "quota_tpd":None,"reset":"upstream","privacy":"libreria locale MIT, privacy upstream; FREELM_KEYLESS=0",
  "registration":"nessuna; venv isolato pin/hash, chiavi esistenti least-privilege"},
}
EVAL_PROMPTS=(
 {"id":"json","prompt":"Rispondi solo JSON {\"ok\":true,\"n\":42}","check":"json_ok"},
 {"id":"tool","prompt":"Usa tool echo con text=ciao","check":"tool_call"},
 {"id":"reason","prompt":"Quanto fa 17*6? Solo numero.","check":"contains_102"},
 {"id":"it","prompt":"Traduci in italiano: the cat sleeps. Solo traduzione.","check":"italian"},
)
def secret_names(path:Path|None=None)->set[str]:
    p=path or Path.home()/".config/fangbridge/secrets.env"; names=set()
    if p.is_file():
        for line in p.read_text(errors="ignore").splitlines():
            s=line.strip()
            if s and not s.startswith("#") and "=" in s:
                names.add(s.split("=",1)[0].replace("export ","").strip())
    return names
def load_secret_value(name:str,path:Path|None=None)->str:
    """Valore solo nel processo chiamante; mai log/status/git."""
    if os.environ.get(name):
        return os.environ[name]
    p=path or Path.home()/".config/fangbridge/secrets.env"
    if not p.is_file():
        return ""
    for line in p.read_text(errors="ignore").splitlines():
        s=line.strip()
        if s.startswith("export "):
            s=s[7:].strip()
        if s.startswith(name+"="):
            return s.split("=",1)[1].strip().strip("\"'")
    return ""
def status(names:set[str]|None=None)->dict[str,Any]:
    names=secret_names() if names is None else names
    providers={}
    for k,v in PROVIDERS.items():
        key_env=v.get("api_key_env")
        anonymous=key_env is None
        key_present=anonymous or key_env in names
        providers[k]={**v,"anonymous":anonymous,"key_present":key_present,
          "blocked":None if key_present else "registrazione/chiave operator"}
    return {"schema":"fangbridge.provider-shadow/1","state":"shadow","data_class":"public",
      "providers":providers,
      "rules":["PUBLIC only","Kilo/Pollinations solo PUBLIC pubblicabile","Malibu mai INTERNAL/SECRET/PII","Baseten crediti Model APIs only mai dedicated/training","Regolo trial timer, nessun auto-paid","AI Horde scartata: prompt su volontari","Fase238 nuovi solo PUBLIC pubblicabile","Raon/Agnes opt-out prima prompt","Zhipu stop se real-name/carta","Agnes promo scade 2026-12-31 mai Pro","no paid fallback","promozione gate operator"]}
def build_request(provider:str,prompt:str,*,stream:bool=True,max_tokens:int=256)->dict[str,Any]:
    if provider not in PROVIDERS: raise ValueError(provider)
    p=PROVIDERS[provider]
    body={"model":p["model"],"messages":[{"role":"user","content":prompt}],
          "stream":stream,"max_tokens":max_tokens,"temperature":0}
    if stream: body["stream_options"]={"include_usage":True}
    return {"url":p["base_url"]+p.get("chat_path","/chat/completions"),"body":body,"api_key_env":p.get("api_key_env")}
def parse_response(provider:str,payload:dict[str,Any])->dict[str,Any]:
    # Inferway late-commit: HTTP200 puo contenere error prima di choices.
    if payload.get("error"): return {"ok":False,"error":str(payload["error"])[:300],"provider":provider}
    choices=payload.get("choices") or []
    msg=(choices[0].get("message") or {}) if choices else {}
    return {"ok":bool(choices),"provider":provider,"content":msg.get("content") or "",
            "tool_calls":msg.get("tool_calls") or [],"usage":payload.get("usage") or {}}
def check_answer(check:str,result:dict[str,Any])->bool:
    text=str(result.get("content") or "")
    if check=="json_ok":
        try: return json.loads(text).get("ok") is True
        except Exception: return False
    if check=="tool_call": return bool(result.get("tool_calls"))
    if check=="contains_102": return "102" in text
    if check=="italian": return "gatto" in text.lower()
    return False
def run_eval(provider:str,transport:Callable[[dict[str,Any]],dict[str,Any]])->dict[str,Any]:
    rows=[]
    for item in EVAL_PROMPTS:
        started=time.perf_counter(); req=build_request(provider,item["prompt"],stream=False)
        try:
            result=parse_response(provider,transport(req)); ok=result["ok"] and check_answer(item["check"],result)
            err=None
        except Exception as exc:
            result={"usage":{}}; ok=False; err=f"{type(exc).__name__}: {exc}"[:200]
        rows.append({"id":item["id"],"ok":ok,"latency_ms":round((time.perf_counter()-started)*1000,2),
                     "usage":result.get("usage",{}),"error":err})
    return {"provider":provider,"shadow":True,"data_class":"public","rows":rows,
            "passed":sum(r["ok"] for r in rows),"total":len(rows)}
def live_transport(api_key:str|None=None,timeout:float=60.0)->Callable[[dict[str,Any]],dict[str,Any]]:
    def call(req:dict[str,Any])->dict[str,Any]:
        headers={"Content-Type":"application/json","User-Agent":"curl/8.5.0"}
        if api_key:
            headers["Authorization"]="Bearer "+api_key
        request=urllib.request.Request(req["url"],data=json.dumps(req["body"]).encode(),
          headers=headers,method="POST")
        with urllib.request.urlopen(request,timeout=timeout) as resp:
            return json.loads(resp.read().decode())
    return call
