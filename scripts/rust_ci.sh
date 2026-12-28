#!/bin/bash
# V7.0.0: Rust CI integration — run cargo test and report
cd /home/user/workspace/openfang-lead-memory
echo "=== RUST CI ==="
cargo test 2>&1
echo "Exit: $?"
