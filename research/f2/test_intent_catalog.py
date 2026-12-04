import sys; sys.path.insert(0, '/home/utente/.deepseek/mcp-servers')
from intent_catalog import classify_intents, canonicalize, resolve_servers
def eq(a,b,msg): assert a==b, f"{msg}: {a} != {b}"
# alias paper/arxiv
eq(canonicalize('arxiv'), 'paper', 'arxiv->paper')
# IT/EN
eq(classify_intents('traduci in inglese')[0], 'translate', 'IT translate')
eq(classify_intents('translate to english')[0], 'translate', 'EN translate')
eq(classify_intents('calcola 2+2')[0], 'math', 'math')
# word boundary: "code" in "codice" non deve matchare il kw inglese "code" da solo? verifichiamo almeno un confine
assert classify_intents('mail') == ['email'], classify_intents('mail')
# paper include arxiv keyword
assert 'paper' in classify_intents('un arxiv paper'), 'arxiv kw -> paper'
# resolve
assert resolve_servers(['paper']) and resolve_servers(['paper'])[0].endswith('arxiv'), 'paper->arxiv server'
print('TEST GOLDEN PASS: 7/7')
