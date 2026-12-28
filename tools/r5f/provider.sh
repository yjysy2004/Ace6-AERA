#!/bin/bash
set -euo pipefail
src=device/oneplus/ktm/mobile_data
aux=tools/r5f/ndk
ndk=${NDK_ROOT:-${ANDROID_NDK_LATEST_HOME:-${ANDROID_NDK_HOME:?}}}
tc=$ndk/toolchains/llvm/prebuilt/linux-x86_64
flags=(--target=aarch64-linux-android30 --sysroot="$tc/sysroot" -fPIE -O2 -ffunction-sections -fdata-sections -I"$src" -I"$aux" -I"$aux/vendor" -Iaera-core -Iaera-core/aera_mobile)
if [[ -n ${RESOURCE_DIR:-} ]]; then flags+=(-resource-dir="$RESOURCE_DIR"); fi
mkdir -p provider-out
export TMPDIR="$PWD/provider-out"
"${CC:-$tc/bin/clang}" "${flags[@]}" -c "$aux/vendor/sha256.c" -o provider-out/sha.o
"${CXX:-$tc/bin/clang++}" "${flags[@]}" -pie -std=c++20 -fexceptions -stdlib=libc++ -rtlib=compiler-rt \
 "$src/daemon.cpp" "$aux/vendor/jsoncpp.cpp" "$aux/tinyxml2.cpp" provider-out/sha.o \
 -Wl,--no-as-needed -lc++ -lc -lm -ldl -Wl,--hash-style=both -Wl,--gc-sections -Wl,-z,max-page-size=16384 -Wl,-s -o provider-out/provider
readelf -d provider-out/provider
