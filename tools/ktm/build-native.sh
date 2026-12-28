#!/bin/bash
# Build the two native components that are source-controlled in this tree:
#   build/native/aera-cellular-provider  (device/oneplus/ktm/mobile_data/daemon.cpp)
#   build/native/aera-mobile-apn         (device/oneplus/ktm/mobile_data/aera_mobile_apn.c)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"

src=device/oneplus/ktm/mobile_data
aux=tools/ktm/ndk
ndk=${NDK_ROOT:-${ANDROID_NDK_LATEST_HOME:-${ANDROID_NDK_HOME:?}}}
tc=$ndk/toolchains/llvm/prebuilt/linux-x86_64
if [[ -z ${RESOURCE_DIR:-} && -d "$tc/lib/clang" ]]; then
  RESOURCE_DIR=$(find "$tc/lib/clang" -mindepth 1 -maxdepth 1 -type d -print | sort -V | tail -1)
fi

flags=(--target=aarch64-linux-android30 --sysroot="$tc/sysroot" -fPIE -O2 -ffunction-sections -fdata-sections
  -I"$src" -I"$aux" -I"$aux/vendor" -Iaera-core -Iaera-core/aera_mobile)
if [[ -n ${RESOURCE_DIR:-} ]]; then flags+=(-resource-dir="$RESOURCE_DIR"); fi

cc_default="$tc/bin/clang"
[[ -x "$cc_default" ]] || cc_default=clang
cxx_default="$tc/bin/clang++"
[[ -x "$cxx_default" ]] || cxx_default=clang++
CC="${CC:-$cc_default}"
CXX="${CXX:-$cxx_default}"

mkdir -p build/native
export TMPDIR="$PWD/build/native"

"$CC" "${flags[@]}" -c "$aux/vendor/sha256.c" -o build/native/sha.o
"$CXX" "${flags[@]}" -pie -std=c++20 -fexceptions -stdlib=libc++ -rtlib=compiler-rt \
  "$src/daemon.cpp" "$aux/vendor/jsoncpp.cpp" "$aux/tinyxml2.cpp" build/native/sha.o \
  -Wl,--no-as-needed -lc++ -lc -lm -ldl -Wl,--hash-style=both -Wl,--gc-sections \
  -Wl,-z,max-page-size=16384 -Wl,-s -o build/native/aera-cellular-provider
"$CC" "${flags[@]}" -pie -rtlib=compiler-rt -O2 \
  "$src/aera_mobile_apn.c" -ldl -o build/native/aera-mobile-apn

readelf -d build/native/aera-cellular-provider
