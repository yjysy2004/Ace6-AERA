# 一加 Ace 6 · PLQ110 / ktm · AERA Test 3

> 实机结论（2026-12-27）：同型号 Ace6 实测所有 ZSTD ramdisk 镜像（Test3、Test3-noi18n、Test2-zstd、Test2-zstd-cryptofix）黑屏，LZ4 镜像正常。Test3 当前是 ZSTD，不能作为可刷版本；翻译、模块包、解密补丁均不是黑屏原因，需改回 LZ4 并缩减内容。

非官方、未实机测试的 Recovery 候选，基于 Test 2 与 AERA 官方 2026-11-15 Nightly 主程序（源码基线 `1cabc50919d2587ba986f679f946f52963130fc1`）。未使用或改写 boot/kernel，Recovery 内不含内核。

## 镜像

- 文件：`recovery.img`
- SHA-256：`40b0467d1c8ca7c2ab83bf357f8c880d02abef5dc772b751003f2d19667107a6`
- 大小：104,857,600 字节
- Ramdisk：ZSTD，压缩后 90,355,270 字节，展开 324,924,928 字节
- AVB 算法：`NONE`，footer 和 vbmeta 校验通过；`avb_max_payload` 104,787,968 字节
- 未签名镜像 90,361,856 字节，距 AVB 上限余量 14,426,112 字节
- CPIO 条目：4447

## 本次变化

### WiFi

- 主程序模块表由 `qca_cld3_peach_v2.ko` 改为 `qca_cld3_kiwi_v2.ko`。
- CNSS 节点改为 `b0000000.qcom,cnss-kiwi`，写入 `fs_ready`，支持开机和界面开关重试。
- 挂载 `/odm`、`/firmware`，并 bind `/vendor/firmware_mnt`。
- 内置完整 kiwi BDF（ODM 3 个文件）和 modem 固件（76 个文件）。

### 网络模块包

按最终 boot 内核的 `/proc/sys/kernel/osrelease` 选择：

- OnePlus 原版：`6.6.118-android15-8-ge10635625ae9-abogki577807702-4k`，内含 44 个 `.ko`，完整网络依赖闭包；加载清单 45 行，其中 `rfkill.ko` 不在 vendor_dlkm。
- UwU：`6.6.142-android15-8-4k-uwu`，内含 80 个 `.ko`，完整网络依赖闭包；加载清单 81 行，其中 `rfkill.ko` 不在 vendor_dlkm。
- 两套模块不混用。UwU 原生 boot 与 UwU AK3 使用同一内核 release，当前共用一套；OnePlus AK3 预留空间，尚未加入新的模块组。
- `rfkill.ko` 仍来自安装系统的 system_dlkm；加载脚本会尝试 system_dlkm/vendor_dlkm 兜底。要做完全自包含，还需要两套 system_dlkm 模块。

### 翻译

- 目录中 37 条修复：9 条 SIM PIN 缺失、26 条 `????` 乱码、2 条英文功能名；中文、繁体中文各 37 条。
- 11 处默认语言引用改为 `zh_CN`。
- 目录压缩后 943,127 字节，展开 3,442,838 字节；仍有大量产品名/协议名保留英文。

### 蜂窝

- `aera-cellular` 服务改为 `/system/bin/aera-cellular-launch`，捕获 stderr 到 `/tmp/recovery.log`。
- 模块加载后预启动 provider，方便下一次看到页面或 provider 日志。
- 尚未证明蜂窝打开问题已修复；需要在实机打开数据页后看页面文字和 provider 日志。

## 离线校验

- AVB footer 和 NONE vbmeta 校验通过。
- boot header 为 v4，kernel_size 为 0。
- Ramdisk ZSTD 解压、CPIO 解析、条目数一致。
- 两套模块文件、加载清单与网络包逐字节一致；固件与网络包一致。
- 目录中没有 `??`，中文/繁体各 37 条变化，11 处语言引用均指向 `zh_CN`。
- WiFi 脚本 shell 语法检查通过，目标为 kiwi CNSS 节点。

## 未验证与限制

- 没有刷入测试；显示、触控、GPU、音频、蜂窝注册、解密、指纹、WPA 连接和 Root 修补仍需实机验证。
- 没有包含任何 boot 内核；适配内核由你单独处理。
- 没有实机验证模块完整依赖闭包全部能加载；`rfkill` 依赖 system_dlkm。
- 没有更新 Test 2 的 `交付/` 目录；Test 2 仍保留为已知可回退版本。

构建脚本：`../archive/tools/build_test3.py`；独立校验脚本：`../archive/tools/verify_test3.py`。
