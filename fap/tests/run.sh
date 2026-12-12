#!/bin/sh
# Build and run the host tests for bridge_msg, bridge_log, bridge_settings, bridge_canned and
# bridge_hw with AddressSanitizer + UBSan.
# Needs only a C11 compiler (clang or gcc); no Flipper SDK. Usage: fap/tests/run.sh
set -eu

here="$(cd "$(dirname "$0")" && pwd)"
out="$(mktemp -d)"
trap 'rm -rf "$out"' EXIT

# The app's version has one home: `version` in pyproject.toml (ufbt gets it through application.fam).
version="$(sed -n 's/^version = "\(.*\)"$/\1/p' "$here/../../pyproject.toml")"
if [ -z "$version" ]; then
    echo "FAIL version: no version in pyproject.toml" >&2
    exit 1
fi

for name in bridge_msg bridge_log bridge_settings bridge_canned bridge_hw; do
    ${CC:-cc} -std=c11 -Wall -Wextra -Werror -fsanitize=address,undefined -O1 \
        -I"$here/.." -DFAP_VERSION="\"$version\"" \
        "$here/../$name.c" "$here/test_$name.c" \
        -o "$out/test_$name"
done

"$out/test_bridge_msg"
"$out/test_bridge_log"
"$out/test_bridge_settings"
"$out/test_bridge_canned"
"$out/test_bridge_hw"
