# 一加 Ace 6（PLQ110 / ktm）AERA Test 6 适配记录与维护手册

最后更新：2026-12-28（Asia/Shanghai）。适用分支：`main`（Test 6 构建与回归工具；原 `r5f` 分支已合并并删除）。仓库已公开。

2026-12-28 的架构整理分支（`arch-cleanup`）把 provider、APN 助手、网络脚本和 Wi-Fi 加载清单全部收回源码，改成“固定底包 + 源码覆盖层 + 单一 recovery shim + 一份清单”；本轮不发布新镜像、不改 v1.0.0。

当前正式版：**v1.0.0 / Test 6 R5i**（2026-12-28 首个正式版；不再做实际功能改动）。已知实机基线：**Test 6 R5b**（自动 APN 已确认）、**Test 6 R5h**（用户反馈：原厂及自定义内核均试过，大部分功能正常，蜂窝仍有三项问题，见下）。

> 本文是维护入口。`recovery.img` 不进 git（100 MiB）；当前底包是 Release `ktm-base-r5e` 的 `R5e.img`，回归产物由 GitHub Actions 上传，默认保留 5 天。此前 `r5f` 分支已合并进 `main` 并删除，`ktm-image.yml` 只是历史文件名。

## 1. 范围与当前状态

目标：在一加 Ace 6（PLQ110 / ktm / project 24851）上，把 AERA Recovery 的 ramdisk 适配到目标机，保留 OTA、FastbootD、7za、网络、触摸、备份/恢复、FinaSU/三套 Root 等功能。**不做整套 ROM，不改用户内核、init_boot 或分区布局。**

当前做法是“重打包 + 局部重编”，不是完整 AOSP 编译：

- 从已验证的 **R5e** 底包出发，替换必要文件和重新编译蜂窝 provider；
- 使用 GitHub 标准运行器自动测试、打包、校验并上传；
- 完整 AOSP 编译仍走 `build-recovery.yml`，需要带 `/srv/aera/android16` 的持久自托管 x64 运行器；目前该运行器数量为 0，所以本轮只交付重打包镜像。

状态速览：

| 版本 | 状态 |
| --- | --- |
| R5b | 自动 APN 已由用户实机确认 |
| R5h | 用户实机（原厂/自定义内核均试过）反馈：大部分功能正常；卡一连接需重试/切卡、卡二运营商名缺失、5G 容易落 4G |
| R5i | **首个正式版 v1.0.0**；本地和 GitHub 自动化全部通过；用户反馈保留两项已知问题：流量卡网络频繁跳 4G、显示的运营商名称与实际卡不符。之后不再做实际功能改动 |
| R5c / R5d | **不要再用**：主程序切卡/运营商钩子导致异常退出/热重启；R5d 用户实机失败 |
| R6 | 精简试验，已暂停，不建议用 |
| R5e / R5f / R5g | 过渡版本，未单独完整实机确认；用于理解和回溯问题 |

## 2. 版本时间线

每个版本的完整说明在构建环境的 `阶段05/Test6-*/说明.md`；镜像本身不在 git。下表只列 Test 6 R 系列；更早的 Test 2/Test 3 见 `docs/Test2-*`、`docs/Test3-说明.md` 和 `archive/tools/续做指导.md`。

| 版本 | 镜像 SHA-256（前 12 位） | 主要改动 | 自动化 | 实机状态 |
| --- | --- | --- | --- | --- |
| R2 | `95cc95598007` | 修复设备字段覆盖；初始挂载/音频/Wi-Fi 槽位与就绪等待 | 本地核查 | 未完整验证 |
| R3 | `251906438f63` | TFLite 去重 | 本地核查 | 未完整验证 |
| R4 | `47b4919e6498` | 简中补全（R3 默认中文已被用户确认） | 本地核查 | 未完整验证 |
| R5 | `b0875ce56bf6` | 自动 APN 候选：读取 telephony DB | 本地 | 未生效（sim_id=-1） |
| R5b | `4cd3e59dccd3` | 自动 APN 修复：sim_id=-1 时按显示名/运营商/首选 XML 推断 | 本地 | **用户确认自动 APN 正常** |
| R5c | `fe6fda4c7003` | 主程序切卡 APN 钩子 + 运营商名钩子 | Unicorn 模拟 | 不推荐；钩子有 PIE 绝对地址问题 |
| R5d | `6a74c6228630` | R5c + provider 设置 RAT 0x7f（5G 试验） | 本地 | 用户实测失败：乱码、网络问题、卡二热重启 |
| R5e | `a3231f820a12` | 回退到 R5b 主程序；provider 修运营商 UTF-16 解码；RAT 默认关闭 | 本地 + GitHub | 未单独确认；云构建底包 |
| R5f | `c2277d51cacf` | R5e + PIE-safe 切卡自动 APN 钩子；首次 GitHub 重打包 | GitHub | 未单独确认 |
| R5g | `36a5f09331ed` | R5f + 云端重编 provider + 全套主机/UI 回归；词库/UI 测试修复 | GitHub 全绿 | 未单独确认 |
| R5h | `51c64ae5e042` | R5g + R2 beta3 内核 Wi-Fi 加载清单（复用 ge106 45 项） | GitHub 全绿 | 用户反馈：大部分正常，蜂窝三项问题 |
| R5i | `e9ef900ec1f9` | R5h + provider 自动重拨、运营商 MCC/MNC 回退、RAT 0x5c + 回读 | GitHub 全绿 | **首个正式版**；已知两项问题，见下 |
| R6 | `57547d4cb244` | 不切功能的精简试验（去掉无引用项） | 本地 | 暂停、不建议用 |

版本继承关系（以云端镜像为准）：

- `R5e` = R5b 主程序 + 重编 provider + `libc++_shared.so`；无 R5c 的两个主程序钩子。
- `R5f` = R5e + 切卡自动 APN 的 PIE-safe 钩子（只改 `system/bin/recovery` 和标签）。
- `R5g` = R5f 行为 + 云端重编 provider（云端 provider SHA `47e61dee…`）+ 全套 CI；相比 R5f，镜像差异只有 provider、清单、标签。
- `R5h` = R5g + `vendor/aera-network/modules/6.6.118-android15-8-ace6-r2-daily-root-4k/load-order.txt`；provider 与 R5g 相同。
- `R5i` = R5h + provider 新逻辑（云端 provider SHA `3b707861…`）；主程序和 UI 二进制与 R5h 相同。

云端动作记录：

- R5f 首次 GitHub 打包：<https://github.com/yjysy2004/Ace6-AERA/actions/runs/52193186467>
- R5g 全量回归：<https://github.com/yjysy2004/Ace6-AERA/actions/runs/52202756000>
- R5h 全量回归：<https://github.com/yjysy2004/Ace6-AERA/actions/runs/52218401348>
- R5i 全量回归：<https://github.com/yjysy2004/Ace6-AERA/actions/runs/52227684232>

> 云端 artifact 默认 5 天后过期。正式版 v1.0.0 已作为 Release 附件保留；底包 `ktm-base-r5e` 必须保持不可变。

## 3. 仓库结构与构建/回归链路

```text
tools/ktm/image-manifest.json     唯一清单：固定底包、源码覆盖层、标签、AVB、shim
tools/ktm/build-native.sh         编译 provider + APN 助手到 build/native/
tools/ktm/build.py                按清单把 R5e 底包 + 覆盖层打成 100 MiB 镜像
tools/ktm/sim_apn_shim.py         唯一的 recovery 二进制切卡 shim
tools/ktm/test_sim_apn_shim.py    shim 的 240 项随机基址模拟测试
tools/ktm/image.py, avbtool.py    CPIO/LZ4/AVB 工具
tools/ktm/checks/                 host/ui/audit/operator/apn_cases/verify_provider
tools/ktm/ndk/                    固定 jsoncpp、tinyxml2、cutils shim 源码
device/oneplus/ktm/mobile_data/   daemon.cpp、aera_mobile_apn.c、operator_name.hpp 等
device/oneplus/ktm/recovery/root/ system/bin 网络脚本 + vendor/.../load-order.txt
aera-core/                        AERA core 源码快照（当前未编入预置 UI 主程序）
archive/tools/                    历史 Test2/Test3 构建/验证脚本和工作目录
docs/                             维护记录、正式版说明、AERA 上游接入说明
```

### 3.1 镜像架构边界

这是**固定底包 + 源码覆盖层**，不是全源码构建：

1. **固定底包**：Release `ktm-base-r5e` 的 `R5e.img`（SHA `a3231f82…`）。包含预置的 AERA UI 主程序、系统库和系统配置；本轮不能重建它。底包信息只写在 `tools/ktm/image-manifest.json`。
2. **源码覆盖层**：`aera-cellular-provider` 和 `aera-mobile-apn` 由 `build-native.sh` 从 `device/oneplus/ktm/mobile_data/` 编译；`aera-mobile-apn-prepare`、`aera-wifi-prepare`、`aera-cellular-launch`、`aera-slot-mounts`、`aera-wlan-wait` 和 ge106/uwu/R2 的 `load-order.txt` 放在 `device/oneplus/ktm/recovery/root/` 对应路径。`build.py` 按清单覆盖进镜像，`audit.py` 逐文件验证镜像内容 == 仓库源码或本次构建产物。
3. **唯一二进制 shim**：`system/bin/recovery` 来自固定底包，由 `tools/ktm/sim_apn_shim.py` 在 `0x93bbc0` 调用点打补丁，用于切卡时选择目标卡的自动 APN。主程序源码和 AERA UI 二进制不能在无全源码构建时重建；这是当前唯一保留的二进制补丁。
4. **标签/AVB/指纹/输出文件名**：全部来自 `tools/ktm/image-manifest.json`；`build.py`、`audit.py`、workflow 不再各自保存版本或底包 SHA。
5. **未变的部分**：AERA UI 源码（含后来的中文词库/UI 测试修复）没有被编入本镜像的 `system/bin/recovery`；要彻底消除这处源码与镜像的差异，仍需完整 AERA manifest 构建（`build-recovery.yml`，自托管 runner）。

本地/云端构建结果目前命名为 `Test6-R5i-arch` / `v1.0.0-arch`，是架构整理验证版，不是新的公开 Release；公开 v1.0.0 镜像保持原样。`arch-cleanup` 分支的云端验证：[run 52275417268](https://github.com/yjysy2004/Ace6-AERA/actions/runs/52275417268)，host 54/54、UI 55/55、镜像审计 10 项、shim 240/240，产物 SHA `f3d1980e9956a6e6a321d8c70affe32ba369508e7915fa51a02d802bc6af4ccd`。

### 3.2 工作流

`.github/workflows/ktm-image.yml` 名为 `Ace6 KTM image + regression`，在 `main` 上由 push（路径涉及 `tools/ktm/**`、`device/oneplus/ktm/**`、`aera-core/**`、工作流本身）或手动触发：

1. **host**：安装 `libjsoncpp-dev`、`libtinyxml2-dev`、`libssl-dev`、`zlib1g-dev`，运行 `tools/ktm/checks/host.py`（54 项）。
2. **ui**：检出 AERA 自己的 LVGL（固定 commit `626794146201c14eb70e030ae188fcaa6c7d376f`），安装 EGL/GLES、freetype、png/jpeg、jsoncpp、tinyxml2、openssl、zlib、ccache，运行 `tools/ktm/checks/ui.py`（55 个 `ui_check` 场景 + 解锁触控）。
3. **image**：`needs: [host, ui]`；从 `tools/ktm/image-manifest.json` 读取底包 release/asset/SHA；用缓存或 `gh release download ktm-base-r5e` 取底包；`test_sim_apn_shim.py` 跑 240 项；`build-native.sh` 编译 provider + APN 助手；`verify_provider.py` 检查；`build.py` 按清单覆盖并生成 100 MiB 镜像；`audit.py … --mock` 审计覆盖层、shim、脚本和清单；最后只在 host 和 ui 都成功时上传 `Ace6-KTM-<sha>`。

缓存：

- 底包：`actions/cache` 键 `ktm-base-<base_sha>`，缓存路径 `inputs/R5e.img`（约 84 MiB）；miss 时从 manifest 的 release 下载。
- pip：`actions/setup-python` 的 pip cache。
- UI：ccache 保存在 `.ccache-ui`，key 依赖 LVGL commit、`aera-core/aeraui/**` 和 `tools/ktm/checks/ui.py`。
- Actions 的 10 GB 缓存只适合这些小包；完整 AOSP 树不能靠它。

### 3.3 本地构建与验证

在仓库根目录：

```bash
export NDK_ROOT=/opt/android-ndk-r30
# 可选：export RESOURCE_DIR="$NDK_ROOT/toolchains/llvm/prebuilt/linux-x86_64/lib/clang/21"
# 可选：CC=clang CXX=clang++（NDK bin 不在本地时）
bash tools/ktm/build-native.sh
g++ -std=c++17 -I tools/ktm/checks -o /tmp/optest tools/ktm/checks/operator.cpp && /tmp/optest
python3 -B tools/ktm/test_sim_apn_shim.py
python3 -B tools/ktm/build.py /path/to/R5e.img build/image
python3 -B tools/ktm/checks/audit.py build/image/recovery.img --mock
```

说明：

- `build.py` 的 cwd 必须是仓库根；它从 `tools/ktm/image-manifest.json` 读取底包、覆盖层、标签和 AVB 信息；输出目录必须不存在（`xb` 创建）。
- `build-native.sh` 自动找 NDK resource-dir；没有 NDK `bin/clang` 时回退到宿主 `clang`/`clang++` 配 NDK sysroot。本地与 GitHub runner 的 provider/APN 助手二进制哈希可能不同；以云端 `SHA256SUMS` 为准。
- 底包 SHA/release/asset 只在 `tools/ktm/image-manifest.json`；换底包只需改这一处，缓存 key 自动跟随新 SHA。
- 镜像为 100 MiB，LZ4 legacy，header v4，无内核；AVB NONE 测试算法；R5e 底包不改。不要为了腾空间删 OTA/FastbootD/7za/网络/触摸/Root。
- 完整 AOSP 构建仍按根 README 使用 `scripts/sync-aosp.sh` 和 `scripts/build-recovery.sh`，目标 `twrp_ktm-eng`；与 `ktm-image.yml` 的固定底包重打包不是同一件事。

## 4. 关键实现与为何这样改

### 4.1 自动 APN（R5 / R5b）

- 程序：`system/bin/aera-mobile-apn`（源码 `device/oneplus/ktm/mobile_data/aera_mobile_apn.c`，由 `build-native.sh` 编译），启动脚本 `aera-mobile-apn-prepare`（源码位于 `device/oneplus/ktm/recovery/root/system/bin/`）。
- 读 `telephony.db` 的 `siminfo`：`_id, sim_id, mcc, mnc, carrier_name, display_name`；读 `settings_global.xml` 的 `multi_sim_data_call`；读 `preferred-full-apn.xml` 的 `name="apn<id>"` 作为最后回退。
- **R5 的坑**：开机早期 `sim_id=-1`，旧查询 `WHERE sim_id>=0` 取不到行，属性全空。R5b 改为读全部行，按 `display_name` 后缀（“1”/“2”）、运营商名/MCC-MNC、首选 XML 推断槽位，并优先用活跃行（`sim_id>=0`）覆盖。
- 写入 `sys.aera.mobile.auto.apn0/1/2`；`aera-mobile-apn-prepare` 在 AERA 恢复偏好前，把当前选中卡（`mobile_subscription`）的 APN 填进 `/data/media/0/AERA/preferences.conf` 的 `mobile_apn`（仅当为空），这样界面能看到预设并让连接可用。
- R5b 已实机确认；不要在未测的情况下改映射顺序（自定义 APN 优先、手填 APN 不被覆盖）。

### 4.2 切卡 APN（R5c 的教训 → R5f）

- R5c 在主程序 `RecoverySwitchMobileSim` 入口（`0x89d408`）和 `RecoveryMobileStatus`（`0x89bae0`）放了钩子。它在代码洞里用了**写死的 APN 属性字符串绝对地址**；主程序是 PIE，运行时基址变化后访问无效地址，是 R5c/R5d 热重启的高度可疑原因（用户点卡二即异常退出）。R5e 先把两个主程序钩子全部撤掉。
- R5f 改为**UI 调用点**（现行实现见 `tools/ktm/sim_apn_shim.py`）（`0x93bbc0`，参数 `x0=state+0xb0`、`w1=目标卡`、`x2=state+0xc8`），代码洞 `0xc26820`，用 `ADR` 取洞内属性键，相对调用 `property_get`（PLT `0xc24880`）和原函数（`0x89d408`）；不写死运行时地址。只在原函数接受切卡后，才把新 APN 写回界面状态。
- 逻辑：目标卡 1/2；当前 APN 为空或是旧自动 APN 时才切换到目标卡的自动属性；手填 APN（不等于旧自动值）、缺少属性、长度超过 22 字节时保持原样。属性键是 `sys.aera.mobile.auto.apn0/1/2`，短字符串格式为“首字节 2×长度 + UTF-16LE 内容”。
- 测试 `tools/ktm/test_sim_apn_shim.py`：用 Keystone 汇编、Unicorn 模拟，随机选择 16 个非零加载基址，覆盖 15 类用例（默认卡、双卡切换、手填、空值、长值、属性缺失、失败返回等），共 240 次断言。不要只测加载地址 0。
- 代码洞/定位是主程序版本相关的；改主程序前先对照 `RecoverySwitchMobileSim`/`RecoveryMobileStatus` 的实际地址和调用点。

### 4.3 蜂窝 provider 与运营商名（R5e/R5i）

- 原厂 AERA 的 provider 只用 4G/数据拨号，不设置 RAT；本机适配后需要重编 `aera-cellular-provider`（R5e 起）。
- 构建：`tools/ktm/build-native.sh`，NDK r30 sysroot，`aarch64-linux-android30`，`libc++` 动态链接，依赖 `libc++_shared.so`、`libc.so`、`libm.so`、`libdl.so`；镜像增加 `/system/lib64/libc++_shared.so`（约 1.4 MB）。`verify_provider.py` 与 `audit.py` 检查架构、NEEDED、ELF 段和目标库；R5g 还做过动态符号解析检查（所有未定义符号都能在镜像自带库中找到）。
- 运营商名来源：QMI `NAS 0x24 Get Serving System` 的 TLV `0x12`（libqmi 定义为 **Current PLMN**）：
  - `MCC`: `guint16`（小端）
  - `MNC`: `guint16`
  - `Description`: 1 字节长度 + 内容（QMI string）
  - 所以 `operator_info[4]` 是长度，名字从 `+5` 开始；R5c 的主程序钩子只处理短串，遇到带填充/长串会跳过，造成实机仍乱码，随后把逻辑移到 provider。
- `operator_name.hpp` 的 `DecodeOperator`：支持纯 UTF-8、UTF-16LE（含 NUL 填充、BOM）、代理对，尾部 NUL 只用于裁掉填充，不破坏最后的 UTF-16 单元。
- **R5i 的卡二修复**：卡二截图显示已连接 `5G` 但没有运营商名。按 provider 代码，只有 `Current PLMN` 的描述会写入 `operator`；所以可能是描述为空，也可能是 TLV 缺失（尚待实机日志确认）。`ResolveOperatorName` 先解码描述，描述为空时用 `OperatorNameFromPlmn` 按 MCC/MNC 回退：460-01/06/09 → 中国联通，460-03/05/11 → 中国电信，460-00/02/04/07/08 → 中国移动，460-15/17 → 中国广电。TLV 缺失或未知 PLMN 时保留空并写日志 `operator PLMN unavailable` / `operator name unavailable (MCC … MNC …)`。
- 诊断日志：`mobile: network <名> / <制式> (MCC … MNC …)`、`mobile: radio technology …` 只在变化时打印，避免每 2.5 秒刷屏。R5i 实机应重点看这些行。

### 4.4 数据呼叫重试与 RAT 模式（R5i）

实机日志中的 `mobile: error: QMI error 14 (request 32) [service 1] [call reason 3/1014]`：

- 服务 1 = WDS，请求 32（0x20）= **Start Network**。
- 呼叫结束原因来自 WDS verbose call end reason TLV 0x11：类型 3 = **CM**（call manager），值 1014 = `CM_UE_RAT_CHANGE`。
- 含义：建立数据呼叫时终端切换了 RAT（4G↔5G），网络把这次呼叫结束。不是 APN 错，也不是证书/信号的问题；用户重试或切卡能成功，是重新拨号的结果。

R5i 的 `daemon.cpp`：

- 对 WDS 0x20 的 `QmiError` code 14 重试：同一会话内等待 2 秒后重拨，最多 3 次（初始 + 2 次重试），日志 `data call interrupted (...); retrying (1/2)`；仍失败才抛错。
- RAT 模式默认 `0x5c`（GSM 0x04 + UMTS 0x08 + LTE 0x10 + NR5G 0x40；不含 CDMA/EVDO/TD-SCDMA）。原 R5d 默认 0x7f 虽被接受但用户仍见 4G，所以这次改为 0x5c，并在 **initial、pre-online、post-bind、post-register** 设置/回读：
  - `NAS 0x33 Set System Selection Preference`，TLV 0x11 = mode_pref（u16）。
  - `NAS 0x34 Get System Selection Preference`，读输出 TLV 0x11 回读，写日志 `RAT mode readback 0x…`。
  - 关闭：`echo 0 > /sdcard/AERA/mobile-rat`（或 `sys.aera.mobile.rat=0`）；文件不存在时用默认 0x5c；`0x7f`/`0x50` 等可手动覆盖（要求值 ≤ 0x7f）。
- 注意：RAT 模式请求是否真正保持 5G 仍取决于 modem/网络/频段配置。若实机日志显示回读 0x5c 但仍频繁掉 4G，下一步要查 NR SA/NSA 频段偏好、网络重选和 `radio technology` 变化，而不是继续加拨号重试。关闭模式设置后应回到原来的 4G 行为，可作为对照。

### 4.5 R2 beta3 内核与 Wi-Fi 加载清单（R5h）

- 用户提供的内核包：`Ace6-R2-daily-root-beta3-AnyKernel3.zip`，SHA-256 `a0167f9b85f9683071565f425f02dae946fcdcf23cfbfd1ae0e587acd36d4667`；内核 `Image` SHA-256 `c1959b62846f8023a24ae27f008246dbf4e44b092d0c7952847dd16b775607bf`；`UTS_RELEASE` = `6.6.118-android15-8-ace6-r2-daily-root-4k`。
- 这个包只替换当前活动槽的 `boot` 内核，**不带 vendor 模块**（`do.modules=0`，modules 只有 placeholder），`vendor_dlkm` / `system_dlkm` 不变。
- AERA 的 `aera-wifi-prepare` 按 `/proc/sys/kernel/osrelease` 查 `/vendor/aera-network/modules/<release>/load-order.txt`；找不到就打印 `no module pack for release …` 并且完全不加载模块，最终 `wlan0 timeout`。
- R5b/ge106 网络包是 45 项依赖闭包；R5h 把同一份 `load-order.txt` 复制到 `vendor/aera-network/modules/6.6.118-android15-8-ace6-r2-daily-root-4k/`，不改模块文件。审计脚本验证两份清单相同、`cnss2.ko`/`wlan_firmware_service.ko` 在清单中，并模拟“无模块文件时从 vendor_dlkm 取模块”的启动顺序（45 次 `insmod` 请求、`fs_ready` 写入、`aera-cellular`/`aera-wlan-ready` 启动）。
- **未确认点**：原厂 ge106 模块的 vermagic 是 `6.6.118-android15-8-o-4k`；beta3 内核 release 是 `ace6-r2-daily-root-4k`，且配置显示 `CONFIG_MODVERSIONS=y`、`CONFIG_MODULE_FORCE_LOAD` 未设。beta3 是否能在 recovery 中接受原厂模块，只能实机看日志：`AERA-wifi: module pack: …` 与 `module unavailable: cnss2`。如果加载失败，需要换模块包/内核侧兼容，不能只靠清单。
- 内核包与 recovery 镜像是两件事；刷内核对 `boot` 分区的改动风险高于刷 recovery。R5i 保留 R5h 的清单。

### 4.6 中文词库与 UI 测试修复（R5g；注意未编入主程序）

- `chinese_catalog_test.py` 的 60 处失败由两类组成：9 条已有词条缺 `zh_CN`/`zh_TW` 译文（18 项）；42 处 UI 代码引用的文案缺词条（38 个唯一 tag）。R5g 补齐并重新生成 `catalog_generated.cpp`，本地和 CI 通过。
- 同时修了 UI 测试的过时前提（只改测试，不改实际行为）：
  - `window_supported`/`Keep AERA`：不支持保留 AERA 的设备不应显示“Keep AERA installed”，原测试却强制要求显示；改为“不支持时不显示、支持时切换并恢复”。
  - 浏览器地址栏：未获得焦点时不应要求光标可见；改为点击前透明、点击后绑定键盘且光标可见、提交后解绑。
  - 清除/恢复页：空选时按钮是 `HIDDEN` 而不是 `DISABLED`；补测隐藏、选择后显示、再次取消隐藏，并模拟事件确认 `Review()` 的空选保护。
  - 安装进度：旧测试查 `Installing`，实际场景应查 `Writing AERA recovery` + 0%/38% 进度。
  - 多分辨率布局测试超时：宽屏/切卡/启动槽场景各有 24–32 组布局，把这三项超时从 45 秒提到 360 秒，组合测试提到 240 秒；未跳过任何断言。
- **重要**：R5g/R5h/R5i 镜像的 `system/bin/recovery` 仍是 R5b 主程序 + R5f 切卡补丁，**UI 主程序没有用修改后的 aera-core 重新编译**（`port.json` 里 `ui_source_rebuilt=false`）。所以新中文词库和 UI 测试修复只在源码/测试层面，不会出现在当前镜像的界面里。要让它们生效，需要完整 AOSP 构建（自托管 runner）或单独替换/重编 UI 二进制。

### 4.7 测试体系与本轮覆盖

GitHub 每次回归（R5i 实际结果）：

| 层 | 数量 | 说明 |
| --- | --- | --- |
| `test_sim_apn_shim.py` | 240 项通过 | 16 个随机基址 × 15 类切卡 APN 用例 |
| `host.py` | 54/54 通过 | Wi-Fi 网络/IP/DHCP、公网 IPv4、SIM/modem/NV/oem info、APN 合成双卡、触控、文件管理、PC/SMB、备份、Root 开关、分区保护、OTA/FastbootD/7za 的 ELF 检查、APN 脚本模拟等 |
| `ui.py` | 55/55 通过 | LVGL 模拟界面：网络标签页、SIM PIN、Wi-Fi 设置、清除/恢复/格式化保护、安装/旁加载进度、文件管理、设置、锁屏、浏览器、插件、备份还原等；全部 `ui_check` 场景 + 解锁触控 |
| `audit.py` | 10 项通过（v1.0.0 时为 9 项） | 镜像大小、逐文件 SHA、源码覆盖层一致性、切卡 shim/旧钩子、ELF 权限/解释器、Wi-Fi 清单、网络启动脚本/服务、A/B+FBE 分区、APN 脚本模拟、beta3 Wi-Fi 加载模拟 |

未覆盖（永远不要把 CI 当作硬件已验证）：

- 真实启动/解密、触摸、指纹、USB 枚举、MTP、ADB、FastbootD、OTA 实际写入、备份恢复和刷写；
- 真实 Wi-Fi 驱动加载/关联、蜂窝注册/数据/5G/切卡重启；
- 完整 AOSP 源码编译、预编译 UI 主程序与源码的一致性；
- R2 beta3 内核模块签名/vermagic 兼容性。

### 4.8 日志与实机排查速查

- 当前/上次 recovery 日志：`/tmp/recovery.log`（进程内）、`/storage/emulated/0/AERA/logs/lastrecoverylog.log`、`recovery_*.log.zip`；诊断 zip 在 `AERA/logs/Diagnostics/`。
- 蜂窝关键行：

```sh
grep -E 'mobile: (data call interrupted|retry|RAT mode readback|RAT mode preference|network |radio technology|operator name|operator PLMN|connected|error)' /tmp/recovery.log
```

- `AERA UI exited with result 2` 在源码枚举里是 `RunResult::kRebootSystem`（请求重启系统），不是“崩溃返回”，先别据此判断 SIGSEGV；`aera.crash_counter` 是上次是否异常退出的计数，`crash_counter=1` 时下一次启动打印 `AERA crashed; disabling MTP as a precaution.` 并禁用 MTP，容易误读。
- `QMI error 14 (request 32) [service 1] [call reason 3/1014]`：见 4.4，是 `UE_RAT_CHANGE` 导致的 WDS 呼叫失败。
- `no module pack for release …`：内核 release 没有 Wi-Fi 加载清单；`module unavailable: cnss2`：清单找到了但模块加载失败。
- 截图/日志文件名时间可能比本地时间早 7 小时（AERA 偏好里的 `timezone=CET-1;…`），这是显示时区，不是事件时间错乱。

## 5. 踩坑与经验

1. **PIE 里不要写死地址**。R5c/R5d 的切卡钩子把 APN 属性键的绝对地址放进代码洞，运行时基址变化即崩溃/热重启；R5f 改为调用点相对钩子 + 洞内 `ADR`。测试必须随机化加载基址。
2. **`result 2` 不是崩溃返回**。它是 `kRebootSystem`；要结合 UI 最后动作和源码枚举判断。`crash_counter` 是下一次启动时对上一次异常退出的计数，不是当前原因。
3. **先分清环境变量**。R5d 那次日志里内核变成自定义 release，Wi-Fi 模块包缺失；后来换回 `ge106…` 又正常。判断蜂窝/重启问题前，先看 `* Kernel:` 和 `AERA-wifi: module pack`。
4. **QMI 字符串是 UTF-16LE 且常带 NUL 填充**。主程序短串钩子会跳过；把解码放到 provider 里，并测试纯 UTF-8、UTF-16LE、BOM、代理对、尾 NUL。
5. **“描述为空”和“名字乱码”是两回事**。UTF-16 解码修好后卡一正常；卡二描述为空，需要 MCC/MNC 回退。看日志区分 `operator name unavailable` 与 `operator PLMN unavailable`。
6. **QMI error 14 不等于 APN 错**。call reason 3/1014 是 `CM_UE_RAT_CHANGE`；要重拨/等 RAT 稳定，不是换 APN。把 QMI TLV 定义查清楚（libqmi `qmi-service-nas.json`/`qmi-service-wds.json`）比猜字段可靠。
7. **RAT 请求 accepted ≠ 生效**。NAS 0x33 返回成功只代表报文被接受；要 `NAS 0x34` 回读并实机看制式。0x7f 在 R5d 上没保住 5G，R5i 才改成 0x5c + 多时点设置 + 回读。
8. **自动 APN 的 `sim_id=-1`**：启动早期 siminfo 可能尚未激活；过滤掉反而取不到。按显示名后缀/运营商/首选 XML 回退，并让活跃行优先。
9. **自定义内核与 Wi-Fi 模块**：AERA 按 `osrelease` 找 `load-order.txt`，没有就不加载；R5h 只解决了“清单缺失”，不保证模块 vermagic/签名被 beta3 内核接受。`CONFIG_MODVERSIONS=y` + `FORCE_LOAD` 未开是风险点。
10. **测试断言也会过时**。删掉/隐藏按钮、延迟获得焦点、阶段标题变化都会让“旧测试”误报；先读 UI 源码确认行为，改测试时保留或加强正反断言，不要为了变绿直接删测试。
11. **多分辨率 UI 测试很慢**。24–32 组布局单靠 45 秒会超时；给这些场景独立放宽超时，别把它们当崩溃。UI 回归约 8–9 分钟是正常的。
12. **GitHub runner 非 root**。模拟脚本里服务会把 `fs_ready` chmod 222，root 下可读、runner 下不可读；测试里读完前要恢复 0600。mock 脚本别把 `PATH` 整体替换成只有 mock 的目录，必须保留系统命令。
13. **本地与云端 provider 哈希不同是正常的**。不同 NDK/clang 环境会产生不同二进制（R5i 本地 `3c7c815c…` vs 云端 `3b707861…`）；以云端 `SHA256SUMS` 和 `port.json` 为准，别用本地哈希核对云端镜像。
14. **新增 CPIO 文件要同时更新两份清单**。新增目录/文件后，`ramdisk-files.txt` 和 `ramdisk-files.sha256sum` 都要重算；`changes` 断言原逻辑只遍历 `e`，新增 key 会 `KeyError`，要用键并集。R5h 第一次本地构建就踩了这个坑。
15. **不要文本规范化第三方源码**。TinyXML2 等文件含 CRLF；通过 GitHub API/脚本上传要按原始字节提交，否则远端树 SHA 会变、diff 无意义。`push_checked.py` 用 blob API + SHA 校验避免此问题。
16. **底包不能随手换/改名**。`ktm-base-r5e` 的 `R5e.img` 和缓存键、SHA 同时绑定；改底包会让所有缓存和验证失效。镜像不进 git（100 MiB，GitHub 限制）。
17. **Actions artifact 只有 5 天**。R5g/R5h/R5i 的云端产物会过期；长期回退副本要另存 Release 或本地。R5b/R5h 等本地镜像也不要被覆盖。
18. **不要把测试数写错**。`image.md` 里 provider 与 PLMN 说明行不是 `- PASS` 开头，所以 R5i 报告是 9 项 PASS，不是 12；核验脚本要按真实输出数。
19. **不要用精简/删功能换空间**。用户明确保留 OTA/FastbootD/7za/语言/网络/触摸/Root；R6 试验已暂停。当前余量约 3.46 MB，足够就不要动。
20. **只做局部重编时，UI/中文库不会进镜像**。R5g 修改了 `aera-core/aeraui` 和词库，但当前镜像的 UI 主程序还是预编译的；`port.json` 的 `ui_source_rebuilt=false` 要诚实写入交付说明。

## 5.1 正式版 v1.0.0（Test 6 R5i）已知问题

2026-12-28 发布的第一个正式版，镜像 SHA-256 `e9ef900ec1f9709c11f14c63ae9d7c4afd6fa3d3dbfe8cd90c6654b79e0ed69b`。发布后不再进行实际功能改动。

1. **流量卡网络频繁跳回 4G**：移动数据会在 4G/5G 间跳变，或从 5G 落回 4G。R5i 的自动重拨和 RAT 0x5c 设置没有消除该问题。
2. **运营商名称显示与实际卡不符**：界面显示的运营商名称可能和当前实际流量卡不一致；不要只凭界面显示判断当前卡。R5i 的 MCC/MNC 回退不能保证在所有卡上显示正确。

以上是用户实机反馈的已知问题，作为本正式版的发布记录保留；没有继续修改功能。刷机前仍需备份当前 boot/recovery，确认可以回退；没有可靠救援时不要刷入。

## 6. 当前限制与待验证

- **R5i 已作为首个正式版发布**，但保留两项已知问题：流量卡网络频繁跳回 4G；显示的运营商名称与实际卡不符。没有继续做硬件修复。
- **5G 掉 4G 的根因未最终确认**。可能是网络重选/覆盖，也可能是模式/频段/NSA 配置；R5i 的 RAT 0x5c 是试验，若更差可用 `echo 0 > /sdcard/AERA/mobile-rat` 关闭对照。
- **卡二运营商回退只在 MCC/MNC TLV 存在时有效**；若日志是 `operator PLMN unavailable`，需要改用 SIM/telephony DB 或别的 QMI 来源，不能只靠当前映射。
- **R2 beta3 内核的 Wi-Fi 模块加载未实机确认**；看 `module pack`/`module unavailable`。若模块被拒，需要内核侧兼容或合适模块包，不是简单改 AERA 脚本。
- **中文新词库与 UI 测试修复未编入当前镜像**；要生效需要完整 AOSP 构建或单独替换 UI 二进制（并重新核对大小/AVB）。
- **完整 AOSP 构建仍缺自托管 runner**；GitHub-hosted 只跑 R5e 底包重打包。升级 AERA core/设备树需另走 `build-recovery.yml`。
- **AVB 是 NONE 测试签名**，不是 OEM 签名；本机只有一台手机、没有可靠救援，刷写/擦除前必须确认 boot 备份和可回退版本。不要在未确认前刷 R5c/R5d/R6。

## 7. 维护/更新流程（下一版）

1. 从 `main` 开短期分支；不要覆盖已有 Release 和旧镜像。
2. 需要改的通常是：
   - 源码：`device/oneplus/ktm/mobile_data/`（provider/APN 助手/运营商解码）、`device/oneplus/ktm/recovery/root/`（网络脚本、Wi-Fi 清单）；
   - 覆盖层：`tools/ktm/image-manifest.json`（新文件/新源码路径/模式/标签/Avb 指纹/版本）；
   - 测试：`tools/ktm/checks/`、`tools/ktm/test_sim_apn_shim.py`；
   - 新增可执行文件时，在 `build-native.sh` 里构建，并在 manifest 的 overlay 中登记为 `build/...` 源；单纯数据文件放设备树并登记。
3. 本地：`build-native.sh` → 单测 → `build.py` → `audit.py --mock`，全部通过再提交。
4. 提交到 `main`（或写 PR；不要 force push），等 `ktm-image.yml` 全绿。
5. 下载 artifact 到 `cloud/`，核对 `SHA256SUMS`、`port.json`、`host.md`/`ui.md`/`image.md` 的 PASS 计数；不要只看“构建成功”。
6. 写版本说明，更新 `CHANGELOG.md`、本文的版本表/状态；需要长期保留的镜像另存 Release。
7. 若要让镜像界面/中文词库与 `aera-core` 同步，必须先有完整 AOSP 构建机；当前固定底包构建不能重建 UI 主程序，不要宣称已经同步。

## 8. 参考

- 底包 Release：`ktm-base-r5e`（资产 `R5e.img`，SHA-256 `a3231f820a12b09236ebdb8edb64b04265eb4567f0c462c859f62f51821ceadd`）
- 工作流：`.github/workflows/ktm-image.yml`（GitHub-hosted 重打包/回归）、`.github/workflows/build-recovery.yml`（自托管 AOSP 构建）
- 当前版本说明：`Test6-R5i/说明.md`（本地工作目录）
- 工具说明：`tools/ktm/README.md`
- libqmi 参考：`data/qmi-service-nas.json`（NAS 0x24/0x33/0x34）、`data/qmi-service-wds.json`（WDS 0x20/0x22/0x2D）；`QMI_WDS_VERBOSE_CALL_END_REASON_CM_UE_RAT_CHANGE` = 1014。
- AERA LVGL 测试固定提交：`AERA-Recovery/android_external_lvgl` `626794146201c14eb70e030ae188fcaa6c7d376f`。
- 并回 AERA 上游的设备树/清单路径：`docs/AERA-upstream-接入说明.md`。
- 应用/平台升级时，先对照 `aera-core` 和 `device/oneplus/ktm` 的真实 diff 再改；不要只信旧说明或旧地址。
