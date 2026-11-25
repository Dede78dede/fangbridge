#!/usr/bin/env python3
"""
FangBridge Mode Coherence Checker — Analizza prompt a 0€ e verifica coerenza col mode.
Se il prompt è complesso ma sei in /zero → suggerisce di passare a DeepSeek pagato.
Se il prompt è semplice ma sei in mode pay → suggerisce /zero per risparmiare.
"""
import json, os, urllib.request

ZERO_FILE = os.path.expanduser("~/.deepseek/data/zero_cost_mode.json")
COHERENCE_FILE = os.path.expanduser("~/.deepseek/data/mode_coherence.json")
OLLAMA = "http://localhost:11434/api/generate"

def is_zero_mode() -> bool:
    try:
        with open(ZERO_FILE) as f: return json.load(f).get("enabled", False)
    except: return False

def classify_prompt(prompt: str) -> dict:
    """
    Classifica il prompt via Ollama gemma3:1b (0€, ~2s).
    Returns: complexity (SIMPLE/MEDIUM/COMPLEX), intent (code/factual/creative/chat)
    """
    system_msg = """Classify this prompt. Return ONLY JSON with these keys:
- complexity: SIMPLE, MEDIUM, or COMPLEX
- intent: code, factual, creative, chat
- needs_quality: true/false (does it need a powerful model?)
- can_be_free: true/false (can a free model handle it?)"""
    
    full_prompt = f"{system_msg}\n\nPROMPT: {prompt[:300]}"
    
    try:
        data = json.dumps({"model": "gemma3:1b", "prompt": full_prompt, "stream": False, 
                          "options": {"num_predict": 100, "temperature": 0.0}}).encode()
        req = urllib.request.Request(OLLAMA, data=data, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=15) as r:
            response = json.loads(r.read()).get("response", "{}")
        
        # Extract JSON from response
        try:
            start = response.index('{')
            end = response.rindex('}') + 1
            return json.loads(response[start:end])
        except:
            return {"complexity": "SIMPLE", "intent": "chat", "needs_quality": False, "can_be_free": True}
    except:
        return {"complexity": "SIMPLE", "intent": "chat", "needs_quality": False, "can_be_free": True}

def check_coherence(prompt: str) -> dict:
    """Check if the prompt intent matches the current mode."""
    zero_mode = is_zero_mode()
    classification = classify_prompt(prompt)
    
    complexity = classification.get("complexity", "SIMPLE")
    needs_quality = classification.get("needs_quality", False)
    can_be_free = classification.get("can_be_free", True)
    
    recommendation = None
    reason = None
    
    if zero_mode and needs_quality and not can_be_free:
        recommendation = "SWITCH_TO_PAID"
        reason = f"Prompt {complexity} requires quality — free models may produce poor results. Use /zero off."
    elif not zero_mode and can_be_free and complexity == "SIMPLE":
        recommendation = "SWITCH_TO_FREE"
        reason = f"Prompt {complexity} can be handled by free models. Use /zero to save costs."
    else:
        recommendation = "OK"
        reason = f"Mode {'zero-cost' if zero_mode else 'paid'} matches prompt {complexity}"
    
    result = {
        "zero_mode": zero_mode,
        "prompt_complexity": complexity,
        "prompt_intent": classification.get("intent", "?"),
        "needs_quality": needs_quality,
        "recommendation": recommendation,
        "reason": reason,
    }
    
    with open(COHERENCE_FILE, 'w') as f:
        json.dump(result, f, indent=2)
    
    return result

if __name__ == "__main__":
    import sys
    prompt = sys.argv[1] if len(sys.argv) > 1 else "test prompt"
    result = check_coherence(prompt)
    print(f"[coherence] Mode={'zero' if result['zero_mode'] else 'paid'}, "
          f"Prompt={result['prompt_complexity']}, "
          f"Recommend={result['recommendation']}: {result['reason']}")
