/* Copyright (C) 2026 AERA Recovery Project contributors
 * SPDX-License-Identifier: Apache-2.0 */
#pragma once

#include <atomic>
#include <cstdint>
#include <mutex>
#include <string>
#include <vector>

namespace aeraui::root {

inline constexpr bool Enabled() {
#if defined(AERA_ENABLE_ROOT_MANAGER) && AERA_ENABLE_ROOT_MANAGER == 1
  return true;
#else
  return false;
#endif
}

enum class Provider { kKernelSU, kKernelSUNext, kFinaSU, kSukiSU, kBakaSU };

struct ProviderInfo {
  Provider provider;
  const char *id;
  const char *name;
  const char *repository;
  const char *ksud;
  std::vector<const char *> manager_packages;
  std::vector<const char *> manager_asset_prefixes;
  std::vector<const char *> manager_asset_tokens;
  std::vector<const char *> manager_asset_excludes;
  std::vector<const char *> module_asset_patterns;
  bool module_archive = false;
};

inline const std::vector<ProviderInfo> &ProviderInfos() {
  static const std::vector<ProviderInfo> providers = {
      {Provider::kKernelSU, "kernelsu", "KernelSU", "tiann/KernelSU",
       "/sbin/ksud", {"me.weishu.kernelsu"}, {"kernelsu_"}, {"release"},
       {"next", "spoof"}, {"lkm-aarch64-{kmi}_kernelsu.ko"}, false},
      {Provider::kKernelSUNext, "kernelsu-next", "KernelSU Next",
       "KernelSU-Next/KernelSU-Next", "/sbin/ksud",
       {"com.rifsxd.ksunext"}, {"kernelsu_next_"}, {"release"}, {"spoof"},
       {"aarch64_{kmi}_kernelsu.ko", "aarch64-{kmi}_kernelsu.ko",
        "{kmi}_kernelsu.ko"},
       false},
      {Provider::kFinaSU, "finasu", "FinaSU", "LyraVoid/FinaSU",
       "/sbin/ksud-fina", {"me.yuki.fina"}, {"finasu_"}, {"release"},
       {"spoof"}, {"aarch64_{kmi}_kernelsu.ko"}, false},
      {Provider::kSukiSU, "sukisu-ultra", "SukiSU Ultra",
       "SukiSU-Ultra/SukiSU-Ultra", "/sbin/ksud", {"com.sukisu.ultra"},
       {"sukisu_"}, {"release"}, {"spoof"},
       {"lkm-aarch64-{kmi}_kernelsu.ko", "aarch64-{kmi}-lkm.zip"}, true},
      {Provider::kBakaSU, "bakasu", "BakaSU", "Baka-SU/BakaSU",
       "/sbin/ksud-baka", {"com.resukisu.resukisu", "org.bakasu.bakasu"},
       {"bakasu_"}, {"arm64-v8a", "release"}, {"wear", "spoof"},
       {"{kmi}_kernelsu.ko", "aarch64-{kmi}_kernelsu.ko"}, false},
  };
  return providers;
}

inline const ProviderInfo &ProviderInfoFor(Provider provider) {
  for (const auto &info : ProviderInfos())
    if (info.provider == provider) return info;
  return ProviderInfos().front();
}
enum class Job {
  kRefreshRelease,
  kPatch,
  kRollback,
  kRefreshModules,
  kEnableModule,
  kDisableModule,
  kRemoveModule,
  kUpdateModule,
  kInstallManager,
  kUninstallManager,
  kInspectTarget,
};

struct Status {
  bool ksud_available = false;
  bool kmi_supported = false;
  bool init_boot_available = false;
  bool storage_ready = false;
  bool finasu_present = false;
  std::string kernel_release;
  std::string kmi;
  std::string slot;
  std::string error;
};

struct PatchInfo {
  bool inspected = false;
  bool patched = false;
  bool aera_verified = false;
  std::string provider;
  std::string version;
  std::string kmi;
  std::string detail;
};

struct Release {
  Provider provider = Provider::kKernelSU;
  bool available = false;
  bool archive = false;
  bool bundled = false;
  std::string version;
  std::string kmi;
  std::string asset_name;
  std::string asset_url;
  std::string local_path;
  std::string sha256;
  uint64_t size = 0;
  std::string error;
};

struct Module {
  std::string id;
  std::string name;
  std::string version;
  int64_t version_code = 0;
  std::string author;
  std::string description;
  bool enabled = true;
  bool remove = false;
  std::string update_json;
  bool update_available = false;
  std::string latest_version;
  int64_t latest_version_code = 0;
  std::string update_zip;
  std::string changelog;
};

struct ManagerStatus {
  bool installed = false;
  bool staged = false;
  bool removal_pending = false;
  std::string package_name;
  std::string detail;
};

struct Request {
  Job job = Job::kRefreshRelease;
  Provider provider = Provider::kKernelSU;
  std::string slot;
  std::string module_id;
  bool verify_target_kernel = false;
};

struct Progress {
  std::atomic<unsigned> value{0};
  std::atomic<uint64_t> downloaded{0};
  std::atomic<uint64_t> total{0};
  std::atomic<bool> cancel{false};
  std::mutex text_mutex;
  std::string status;
  std::string detail;
  bool has_inspection = false;
  Status inspected_target;
  PatchInfo inspected_patch;
  Release inspected_offline;
};

Status Probe();
Status ProbeSlot(const std::string &slot);
PatchInfo InspectSlot(const std::string &slot);
Release BundledRelease(Provider provider, const std::string &kmi);
Release CachedRelease(Provider provider);
std::vector<Module> InstalledModules();
ManagerStatus InspectManager(Provider provider);
bool PatchUpdateAvailable(const PatchInfo &patch, Provider provider,
                          const Release &release);
bool Run(const Request &request, Progress &progress);
const char *ProviderName(Provider provider);

}  // namespace aeraui::root
