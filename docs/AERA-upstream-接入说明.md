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

## 怎么让 Ace 6 出现在 AERA 官网设备列表

`aera-recovery.com/downloads` 当前列出的 11 个设备都标注 “Maintained by AERA Project”，官网分发的是 **AERA ZIP**（当前构建加最多 4 个历史 ZIP），安装时再从中取出 `recovery.img`。我们公开的 `v1.0.0` 是 100 MiB 的 raw `recovery.img`（R5e 底包重打包），不是官网的 ZIP 发布物。

AERA 官网的维护者门户 `/portal/login` 没有公开注册；页面写明 **“Maintainer accounts are created by project administrators.”** 官网社区页/FAQ 给出的入口是：

- **Device Requests topic**：Telegram 社群 <https://t.me/aera_recovery_project> 里的 Device Requests 主题；官网明确说设备 bring-up/移植请求发这里，不要发邮件。
- 官网社区页也写明：愿意自己开发、测试或维护移植的人非常欢迎；一般合作/问题可联系 `support@aera-recovery.com`，但设备请求优先 Telegram。
- 开发者 wiki：<https://aera-recovery.com/wiki>；源码：<https://github.com/AERA-Recovery>。

建议的申请顺序：

1. 在 Telegram 的 Device Requests topic 里说明你愿意提供并维护 **OnePlus Ace 6（PLQ110 / ktm / project 24851）**，附公开仓库、设备树位置、当前 v1.0.0 和已知问题；直接说明目前是重打包镜像、还没有完整 AERA 源码树构建，询问官方上架/维护者加入流程。
2. 与管理员确认需要补齐的内容：通常是 AERA manifest 全源码构建出的 ZIP、设备树归属/仓库、稳定版/夜间版说明和测试反馈。官网要求 ZIP 必须使用真实构建产物、真实时间戳/大小/SHA-256，并诚实写明已知限制。
3. 维护者账号由项目管理员创建；开通后登录 Maintainer portal，管理设备、发布构建和社区说明。不是点官网按钮就能自助添加。
4. 在官网真正接收前，不要宣称“官方支持”；AERA 开发者 wiki 明确说：**公开仓库不等于官方设备支持**。我们的公开仓库与 v1.0.0 目前仍是社区/个人维护版本。

可直接在 Device Requests topic 使用的英文消息模板：

```text
Hello AERA team, I would like to offer an OnePlus Ace 6 (PLQ110 / ktm, project 24851) port for the device list.
Public repo: https://github.com/yjysy2004/Ace6-AERA
v1.0.0: https://github.com/yjysy2004/Ace6-AERA/releases/tag/v1.0.0
Device tree: device_oneplus_ktm / device/oneplus/ktm (same structure as dodge).
Current status: raw 100 MiB recovery.img repacked from the prebuilt R5e base; not yet a full AERA manifest build.
Known issues: mobile data frequently drops back to 4G; the displayed operator name may not match the actual SIM.
I can test and maintain the port. Could you advise on official listing / maintainer onboarding and whether an AERA-source-build ZIP is required?
```

