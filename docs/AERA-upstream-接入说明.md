# 并回 AERA 上游：接入方式与建议路径

参考：AERA-Recovery `android_manifest` 的 `README.md`（`aera-16.0` 分支）、`android_device_oneplus_dodge-AERA` 设备树，以及本仓库的 `device/oneplus/ktm`。

## AERA 是怎么加新机型的

AERA 不是把设备树放进公共 manifest 后自动支持；每个机型是**独立设备仓库**，公共清单只提供 AOSP/AERA 共用的 recovery 栈：

- `android_manifest`（`aera-16.0`）：提供 `default.xml`、`twrp-default.xml`、`aera.xml`；当前 `aera.xml` 里可以看到 `device/oneplus/dodge`、`device/oneplus/infiniti` 这样的设备 project 行。
- 设备仓库命名：`android_device_<vendor>_<codename>-AERA`，例如 `android_device_oneplus_dodge-AERA`、`android_device_oneplus_macan-AERA`（Ace 6T）。
- manifest README 明确说：设备树通常单独 clone，不要假设它已经在公共 manifest 里。构建示例：

```bash
repo init -u https://github.com/AERA-Recovery/android_manifest.git -b aera-16.0
repo sync -c --force-sync --no-clone-bundle --no-tags -j$(nproc)
git clone -b aera-16.0 https://github.com/AERA-Recovery/android_device_oneplus_<codename>-AERA.git \
  device/oneplus/<codename>
source build/envsetup.sh
lunch twrp_<codename>-eng
mka adbd recoveryimage
```

（manifest README 的 dodge 示例曾写 `twrp_dodge-bp2a-eng`，但当前 dodge 的 `AndroidProducts.mk` 声明是 `twrp_dodge-eng`；以本机 `lunch` 列出的目标为准。ktm 当前声明 `twrp_ktm-eng`。）

设备树负责的是**设备专属**内容：`AndroidProducts.mk`、`twrp_<codename>.mk`、`aera_<codename>.mk`、`device.mk`、`BoardConfig.mk`、`recovery/`（init、fstab/flags、root 工具与预置库）、`security/`、`audio/`、`gpu/`、`mobile_data/`、`system.prop`、`vendorsetup.sh` 等。可复用的 recovery 行为应放到共享 AERA 项目（`android_bootable_recovery`、`android_vendor_recovery` 等），不要塞进单一设备树。上游贡献政策要求保留原作者署名，设备特有改动留在设备树中。

## 我们 ktm 设备树的现状

本仓库已经有 `device/oneplus/ktm`，结构与 dodge 对齐：

- 产品入口：`AndroidProducts.mk` → `twrp_ktm.mk` → `device.mk` → `aera_ktm.mk`，lunch 目标 `twrp_ktm-eng`。
- 包含 ktm 专属的显示/触控/音频/GPU/指纹/KeyMint/FBE/动态分区配置、`recovery/` 资源和 `mobile_data/`；`vendorsetup.sh` 设置 `AERA_ENABLE_MOBILE_DATA=1`、`AERA_ENABLE_ROOT_MANAGER=1`。
- 设备树 README 说明了来源和限制；`patches/aera-finasu-coexist.patch` 需要应用到 AERA core。
- **它还没有在完整 AOSP 树里编译验证过**；目前公开的 `v1.0.0` 是从预置 `R5e` 镜像重打包，不是从 AERA manifest 全源码编译的。要并回上游，第一步必须补上这项。

## 建议的并入路径

1. **先在完整 AERA 树证明能编**：按上面的命令 sync `aera-16.0`，把 `device/oneplus/ktm` 放进 `device/oneplus/ktm`，应用 `aera-finasu-coexist.patch`（如果上游 core 还没有该改动），执行 `lunch twrp_ktm-eng`、`mka adbd recoveryimage`。记录完整构建日志、产物哈希和实机验证范围。
2. **拆分核心改动**：把我们在 `aera-core` 的修改分成通用和 ktm 专属两类。通用的（FinaSU 共存、中文词库/UI 测试等）向 `AERA-Recovery/android_bootable_recovery` 提 PR；ktm 硬件配置/预置库留在设备树。不要把设备专属的东西混进共享 core。
3. **清理并发布设备仓库**：以 `device/oneplus/ktm` 为内容创建/请求创建 `AERA-Recovery/android_device_oneplus_ktm-AERA`（分支 `aera-16.0`）；保留 GPL/OrangeFox/AOSP 等原始许可证和署名，去掉本地测试路径、临时文件和与上游无关的脚本。README 写明：硬件支持状态、已知问题（流量卡网络频繁跳 4G；运营商显示与实际卡不符）、是否已实机验证、依赖的 core 补丁。
4. **清单登记**：在 `AERA-Recovery/android_manifest` 的 `aera.xml` 里按 dodge/infiniti 的形式加入：

```xml
<project path="device/oneplus/ktm" name="android_device_oneplus_ktm-AERA" remote="AERA" revision="aera-16.0"/>
```

是否加入公共 manifest 由 AERA 维护者决定；如果暂不接收，manifest README 的“单独 clone 设备树”路径也可以先提供构建说明。
5. **提交 PR/Issue**：没有 AERA-Recovery 组织写权限时，先 fork 设备仓库/清单，在 PR 或 Issue 里附上：设备树仓库、core 补丁、完整构建结果、`v1.0.0` 的已知问题和实机反馈、以及本仓库链接。AERA manifest 的同步是公开 HTTPS，推送则需要有权限的 SSH key。
6. **上游不要直接复用重打包产物**：`v1.0.0` 的 R5e 底包重打包路线用于实机快速迭代；上游 AERA 要的是从 manifest 全源码编译出的 recovery。两者需要分别验证。R2 beta3 内核的 Wi-Fi 加载清单是我们针对自定义内核的兼容补齐，不应假设上游会接受自定义内核；如果 beta3 模块在 recovery 中仍无法加载，应在上游设备 README 写明。

## 相关 AERA 参考

- Manifest：<https://github.com/AERA-Recovery/android_manifest/tree/aera-16.0>
- dodge 设备树（结构参考）：<https://github.com/AERA-Recovery/android_device_oneplus_dodge-AERA/tree/aera-16.0>
- macan 设备树（OnePlus Ace 6T，SM8750 家族参考）：<https://github.com/AERA-Recovery/android_device_oneplus_macan-AERA>
- 本仓库设备树：`device/oneplus/ktm`；本文档对应公开正式版 `v1.0.0`。
