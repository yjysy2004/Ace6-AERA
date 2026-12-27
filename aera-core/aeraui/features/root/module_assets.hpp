/* Copyright (C) 2026 AERA Recovery Project contributors
 * SPDX-License-Identifier: Apache-2.0 */
#pragma once

#include "root_manager.hpp"

namespace aeraui::root {
inline std::vector<std::string> ModuleAssetNames(Provider provider,
                                                const std::string &kmi) {
  std::vector<std::string> names;
  for (const char *pattern : ProviderInfoFor(provider).module_asset_patterns) {
    std::string name(pattern);
    const std::string placeholder = "{kmi}";
    size_t offset = 0;
    while ((offset = name.find(placeholder, offset)) != std::string::npos) {
      name.replace(offset, placeholder.size(), kmi);
      offset += kmi.size();
    }
    names.push_back(std::move(name));
  }
  return names;
}

inline bool ModuleAssetArchive(Provider provider, const std::string &name) {
  constexpr char suffix[] = "-lkm.zip";
  return ProviderInfoFor(provider).module_archive &&
      name.size() >= sizeof(suffix) - 1 &&
      name.compare(name.size() - (sizeof(suffix) - 1), sizeof(suffix) - 1, suffix) == 0;
}
}  // namespace aeraui::root
