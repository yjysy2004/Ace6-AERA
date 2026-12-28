/* Copyright (C) 2026 AERA Recovery Project contributors
 * SPDX-License-Identifier: Apache-2.0 */
#pragma once

#include <sys/stat.h>
#include <unistd.h>

namespace aeraui::root {

// FinaSU is a distinct forked root provider. Its patched kernel must be paired
// with FinaSU userspace; AERA must not treat it as KernelSU and rewrite it.
constexpr bool FinaSUMarkers(bool daemon, bool ksu_dir, bool sui, bool susfs,
                             bool module) {
  return daemon && ksu_dir && (sui || susfs || module);
}

inline bool IsFinaSUPresent() {
  struct stat sb{};
  const auto directory = [&sb](const char *path) {
    return lstat(path, &sb) == 0 && S_ISDIR(sb.st_mode);
  };
  const bool daemon = lstat("/data/adb/ksud", &sb) == 0 &&
                      S_ISREG(sb.st_mode) && access("/data/adb/ksud", X_OK) == 0;
  return FinaSUMarkers(
      daemon, directory("/data/adb/ksu"),
      directory("/data/adb/ksu/sui"),
      directory("/data/adb/ksu/finasu-susfs"),
      directory("/data/adb/modules/finasu-sui"));
}

}  // namespace aeraui::root
