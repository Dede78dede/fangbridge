"""Demo Hello Plugin."""
def hello(name: str = "world") -> str:
    return f"Hello, {name}!"

def echo(text: str) -> str:
    return f"Echo: {text}"
