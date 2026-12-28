import asyncio, importlib.util, json, sys, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'mcp-servers')); sys.path.insert(0,str(ROOT/'src'))
from intent_catalog import CATEGORIES, classify_route, catalog_version
from fangbridge.discoverability import route as discover_route
from fangbridge.core.router import IntentRouter

def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path); mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); return mod

class R3(unittest.TestCase):
 def test_golden_18(self):
  cases={'email':'leggi email inbox','drive':'apri documento drive','calendar':'calendario riunione','tasks':'todo promemoria','code':'bug python codice','security':'audit sicurezza password','memory':'ricorda memoria engram','system':'installa docker shell','web':'cerca notizie web','paper':'paper arxiv pubblicazione','health':'stato health log','translate':'traduci in inglese','math':'calcola formula sympy','llm':'genera prompt llm','phone':'telefono android sms','debate':'dibatti analizza pro/contro','decide':'decidi scegli valuta','rag':'cerca nei documenti rag'}
  self.assertEqual(set(cases),set(CATEGORIES))
  for intent,q in cases.items(): self.assertIn(intent,classify_route(q)['intents'],q)
 def test_negation_ambiguity_nomatch_version(self):
  r=classify_route('non cercare email, ma paper arxiv'); self.assertEqual(r['intents'],['paper']); self.assertIn('email',r['negated_intents'])
  self.assertTrue(classify_route('email calendario')['ambiguous'])
  r=classify_route('xyz'); self.assertEqual(r['fallback'],'safe-read'); self.assertTrue(r['low_confidence'])
  self.assertTrue(catalog_version().startswith('sha256:'))
 def test_hook_meta_discover_src_parity(self):
  hook=load('hook_r3',ROOT/'hooks/message_submit_hook.py')
  q='non email, ma paper arxiv'
  self.assertEqual(hook.classify_route(q),classify_route(q))
  self.assertNotIn('CATEGORIES = {',(ROOT/'hooks/message_submit_hook.py').read_text())
  d=discover_route(q,data_class='public')
  self.assertEqual(d['intent_route']['intents'],['paper'])
  src=asyncio.run(IntentRouter().classify('bug python codice'))
  self.assertEqual(src['domain'],'code'); self.assertIn('code',src['intents'])
  meta=(ROOT/'mcp-servers/fangbridge_meta_router.py').read_text()
  self.assertIn('from intent_catalog import classify_route',meta)
  self.assertIn('d.get("catalog_version") != catalog_version()',meta)
if __name__=='__main__': unittest.main()
