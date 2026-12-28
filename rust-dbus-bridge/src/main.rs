/// FangBridge Rust Bridge — Minimal MCP + Shell + D-Bus executor.
/// No external deps beyond serde_json. ~3 MB binary.

use std::io::{self, BufRead, Write};
use std::process::Command;

fn handle(req: &serde_json::Value) -> serde_json::Value {
    let method = req["method"].as_str().unwrap_or("");
    let id = &req["id"];
    
    match method {
        "tools/list" => serde_json::json!({
            "jsonrpc": "2.0", "id": id,
            "result": {
                "tools": [
                    {"name":"rust_shell","description":"Execute shell command","inputSchema":{"type":"object","properties":{"cmd":{"type":"string"}},"required":["cmd"]}},
                    {"name":"rust_sysinfo","description":"System info (RAM, CPU, disk)","inputSchema":{"type":"object"}},
                    {"name":"rust_dbus","description":"Listen for D-Bus signals","inputSchema":{"type":"object","properties":{"interface":{"type":"string"},"duration_s":{"type":"integer"}}}},
                ]
            }
        }),
        "tools/call" => {
            let tool = req["params"]["name"].as_str().unwrap_or("");
            let args = &req["params"]["arguments"];
            match tool {
                "rust_shell" => {
                    let cmd = args["cmd"].as_str().unwrap_or("echo ok");
                    let output = Command::new("sh").arg("-c").arg(cmd).output();
                    match output {
                        Ok(o) => serde_json::json!({
                            "jsonrpc":"2.0","id":id,
                            "result":{"content":[{"type":"text","text":String::from_utf8_lossy(&o.stdout)}]}
                        }),
                        Err(e) => serde_json::json!({
                            "jsonrpc":"2.0","id":id,"error":{"code":-32000,"message":e.to_string()}
                        }),
                    }
                }
                "rust_sysinfo" => {
                    let mem = Command::new("free").arg("-h").output()
                        .map(|o| String::from_utf8_lossy(&o.stdout).to_string())
                        .unwrap_or_default();
                    serde_json::json!({
                        "jsonrpc":"2.0","id":id,
                        "result":{"content":[{"type":"text","text":mem}]}
                    })
                }
                "rust_dbus" => {
                    let iface = args["interface"].as_str().unwrap_or("");
                    let dur = args["duration_s"].as_i64().unwrap_or(5);
                    let cmd = format!("timeout {} dbus-monitor --session \"interface='{}'\" 2>/dev/null | head -10", dur, iface);
                    let output = Command::new("sh").arg("-c").arg(&cmd).output();
                    match output {
                        Ok(o) => serde_json::json!({
                            "jsonrpc":"2.0","id":id,
                            "result":{"content":[{"type":"text","text":String::from_utf8_lossy(&o.stdout)}]}
                        }),
                        Err(e) => serde_json::json!({
                            "jsonrpc":"2.0","id":id,"error":{"code":-32000,"message":e.to_string()}
                        }),
                    }
                }
                _ => serde_json::json!({"jsonrpc":"2.0","id":id,"error":{"code":-32601,"message":"Unknown tool"}}),
            }
        }
        _ => serde_json::json!({"jsonrpc":"2.0","id":id,"error":{"code":-32601,"message":"Not found"}}),
    }
}

fn main() {
    let stdin = io::stdin();
    for line in stdin.lock().lines() {
        let line = match line {
            Ok(l) => l,
            Err(_) => break,
        };
        if line.is_empty() { continue; }
        let req: serde_json::Value = match serde_json::from_str(&line) {
            Ok(r) => r,
            Err(_) => continue,
        };
        let resp = handle(&req);
        println!("{}", serde_json::to_string(&resp).unwrap_or_default());
        io::stdout().flush().ok();
    }
}
