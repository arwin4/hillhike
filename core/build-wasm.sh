#!/bin/sh
# Build the WebAssembly search and copy it into the web app (web/src/search/).
# Needs: rustup target add wasm32-unknown-unknown
set -e
cd "$(dirname "$0")"
cargo build --release --lib --target wasm32-unknown-unknown
cp target/wasm32-unknown-unknown/release/hillhike_core.wasm ../web/src/search/hillhike_core.wasm
ls -l ../web/src/search/hillhike_core.wasm
