# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge WebSocket Server — Full-duplex real-time bridge on :4202.
Upgrade from SSE (push-only) to WebSocket (bidirectional).
Zero deps: Python stdlib asyncio + websockets protocol handshake."""
import json, sys, os, time, asyncio, hashlib, base64, struct, threading, subprocess

PORT = 4204
BASE = os.path.expanduser("~/.deepseek/mcp-servers")
ENGRAM_BIN = "/home/linuxbrew/.linuxbrew/bin/engram"
GK = os.environ.get("GEMINI_API_KEY", "")

# Shared state
state = {"ram":"","disk":"","uptime":"","online":"NO","mcp":0,"memory":{},"engram":0,"timers":{},"ts":0}
clients: set = set()
lock = asyncio.Lock()

def sh(cmd):
    try: return subprocess.run(cmd,shell=True,capture_output=True,text=True,timeout=5).stdout.strip()
    except: return "?"

def collect():
    global state
    state["ram"] = sh("free -h|grep Mem|awk '{print $3\"/\"$2\" (\"$7\" free)\"}'")
    state["disk"] = sh("df -h /|tail -1|awk '{print $3\"/\"$2\" (\"$5\")\"}'")
    state["uptime"] = sh("uptime -p")
    state["online"] = "YES" if sh("ping -c1 -W1 1.1.1.1>/dev/null 2>&1 && echo YES||echo NO") == "YES" else "NO"
    state["mcp"] = len([f for f in os.listdir(BASE) if f.startswith("fangbridge_") and f.endswith(".py")])
    state["ts"] = time.time()

async def handle_ws(reader, writer):
    """Handle WebSocket connection."""
    addr = writer.get_extra_info('peername')
    print(f"[ws] Connected: {addr}", file=sys.stderr)
    
    # Read HTTP upgrade request
    data = await reader.read(4096)
    headers = data.decode()
    
    # Extract WebSocket key
    ws_key = ""
    for line in headers.split('\r\n'):
        if line.lower().startswith('sec-websocket-key:'):
            ws_key = line.split(':')[1].strip()
    
    if not ws_key:
        writer.close()
        return
    
    # Compute accept key
    accept = base64.b64encode(hashlib.sha1((ws_key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()).decode()
    
    # Send upgrade response
    response = (
        "HTTP/1.1 101 Switching Protocols\r\n"
        "Upgrade: websocket\r\n"
        "Connection: Upgrade\r\n"
        f"Sec-WebSocket-Accept: {accept}\r\n"
        "\r\n"
    )
    writer.write(response.encode())
    await writer.drain()
    
    async with lock:
        clients.add(writer)
    
    try:
        # Send initial state
        await ws_send(writer, json.dumps({"type":"state","data":state}))
        
        while True:
            try:
                msg = await asyncio.wait_for(ws_recv(reader), timeout=30)
                if msg is None:
                    break
                # Handle incoming commands
                try:
                    cmd = json.loads(msg)
                    if cmd.get("type") == "command":
                        action = cmd.get("action","")
                        if action == "refresh":
                            collect()
                            await ws_send(writer, json.dumps({"type":"state","data":state}))
                        elif action == "shutdown":
                            await ws_send(writer, json.dumps({"type":"ack","message":"shutting down"}))
                            break
                except:
                    pass
            except asyncio.TimeoutError:
                # Send heartbeat
                collect()
                await ws_send(writer, json.dumps({"type":"state","data":state}))
    except Exception:
        pass
    finally:
        async with lock:
            clients.discard(writer)
        writer.close()

async def ws_send(writer, message):
    """Send WebSocket text frame."""
    data = message.encode()
    frame = bytearray()
    frame.append(0x81)  # FIN + text opcode
    if len(data) < 126:
        frame.append(len(data))
    elif len(data) < 65536:
        frame.append(126)
        frame.extend(struct.pack('>H', len(data)))
    else:
        frame.append(127)
        frame.extend(struct.pack('>Q', len(data)))
    frame.extend(data)
    try:
        writer.write(bytes(frame))
        await writer.drain()
    except:
        pass

async def ws_recv(reader):
    """Receive WebSocket frame."""
    hdr = await reader.readexactly(2)
    opcode = hdr[0] & 0x0F
    if opcode == 0x08:  # Close
        return None
    if opcode == 0x09:  # Ping
        return "ping"
    
    length = hdr[1] & 0x7F
    if length == 126:
        length = struct.unpack('>H', await reader.readexactly(2))[0]
    elif length == 127:
        length = struct.unpack('>Q', await reader.readexactly(8))[0]
    
    mask = await reader.readexactly(4)
    payload = await reader.readexactly(length)
    
    # Unmask
    unmasked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
    return unmasked.decode()

async def main_async():
    collect()
    server = await asyncio.start_server(handle_ws, '127.0.0.1', PORT)
    print(f"[ws] WebSocket server on :{PORT}", file=sys.stderr)
    async with server:
        await server.serve_forever()

def main() -> None:
    asyncio.run(main_async())

if __name__ == "__main__":
    main()
