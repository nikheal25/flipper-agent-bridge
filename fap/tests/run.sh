#!/bin/sh
# Build and run the host tests for bridge_msg, bridge_log, bridge_settings, bridge_canned and
# bridge_hw with AddressSanitizer + UBSan.
# Needs only a C11 compiler (clang or gcc); no Flipper SDK. Usage: fap/tests/run.sh
set -eu

here="$(cd "$(dirname "$0")" && pwd)"
out="$(mktemp -d)"
trap 'rm -rf "$out"' EXIT

# The version on the About page (APP_VERSION) and the one in the app manifest must be the same.
header_version="$(sed -n 's/^#define APP_VERSION "\(.*\)"$/\1/p' "$here/../bridge_settings.h")"
fam_version="$(sed -n 's/^ *fap_version="\(.*\)",$/\1/p' "$here/../application.fam")"
if [ -z "$header_version" ] || [ "$header_version" != "$fam_version" ]; then
    echo "FAIL version: APP_VERSION \"$header_version\" != fap_version \"$fam_version\"" >&2
    exit 1
fi

for name in bridge_msg bridge_log bridge_settings bridge_canned bridge_hw; do
    ${CC:-cc} -std=c11 -Wall -Wextra -Werror -fsanitize=address,undefined -O1 \
        -I"$here/.." \
        "$here/../$name.c" "$here/test_$name.c" \
        -o "$out/test_$name"
done

"$out/test_bridge_msg"
"$out/test_bridge_log"
"$out/test_bridge_settings"
"$out/test_bridge_canned"
"$out/test_bridge_hw"
