#!/bin/sh
set -eu

if [ "$(/usr/bin/uname -s)" != Darwin ]; then
  echo 'image-generation-tool MCP: this launcher requires macOS' >&2
  exit 1
fi

rust_binary=${MICU_MCP_BINARY:-"$HOME/Library/Application Support/image-generation-tool/bin/image-generation-tool"}
if [ ! -x "$rust_binary" ]; then
  echo 'image-generation-tool MCP: install the Rust binary or set MICU_MCP_BINARY' >&2
  exit 1
fi
# The Rust configuration loader reads Keychain without exposing the key to this shell.
exec "$rust_binary" serve
