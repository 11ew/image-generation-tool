#!/bin/sh
set -eu
project_root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$project_root"
cargo build --locked --release --bin image-generation-tool
exec "$project_root/target/release/image-generation-tool" install "$@"
