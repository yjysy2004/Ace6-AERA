#!/bin/bash
# Build the source-controlled automatic APN helper.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"
src=device/oneplus/ktm/mobile_data
ndk=${NDK_ROOT:-${ANDROID_NDK_LATEST_HOME:-${ANDROID_NDK_HOME:?}}}
tc=$ndk/toolchains/llvm/prebuilt/linux-x86_64
CC="${CC:-$tc/bin/clang}"
[[ -x "$CC" ]] || CC=clang
mkdir -p build/native
export TMPDIR="$PWD/build/native"
"$CC" --target=aarch64-linux-android30 --sysroot="$tc/sysroot" -fPIE -O2 \
  -I"$src" -pie -rtlib=compiler-rt "$src/aera_mobile_apn.c" -ldl \
  -o build/native/aera-mobile-apn
file build/native/aera-mobile-apn
