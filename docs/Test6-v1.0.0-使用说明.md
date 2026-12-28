# 一加 Ace 6 AERA Recovery v1.0.0（Test 6 R5i）

首个正式版，发布日期 2026-12-28。适用于 OnePlus Ace 6（PLQ110 / ktm / project 24851）。

镜像：`recovery.img`（100 MiB）  
SHA-256：`e9ef900ec1f9709c11f14c63ae9d7c4afd6fa3d3dbfe8cd90c6654b79e0ed69b`

## 已知问题

以下问题在发布时保留，**之后不再做实际功能改动**：

1. **流量卡网络老是跳回 4G**：移动数据会在 4G/5G 之间跳变，或从 5G 落回 4G。
2. **显示的运营商名称和实际流量卡不符**：界面里看到的运营商名可能不是你当前实际使用的流量卡；不要只凭界面显示判断当前卡。

## 下载与校验

- `recovery.img`（上面的 SHA-256）
- `SHA256SUMS`（把 `recovery.img` 和 `SHA256SUMS` 放同一目录后执行 `sha256sum -c SHA256SUMS`）
- `README-zh.md`（本文件；Release 附件名）

## 刷入前请确认

- 仅适用于 OnePlus Ace 6（PLQ110 / ktm）。本镜像为 100 MiB，刷入当前槽的 `recovery` 分区，不需要擦除数据。
- 先备份当前可用的 `boot` 和 `recovery`，确认有回退路径。只有一台手机、没有可靠救援方式时不要直接刷入。
- 按你已验证的刷入方式操作，确认当前活动槽位后再刷；不要把本镜像写入 `boot`、`vendor_dlkm`、`system_dlkm` 或其他分区。
- AVB 使用 NONE 测试签名，不是 OEM 签名；不要据此对引导链/锁机状态做假设。
- 已知问题（网络跳 4G、运营商显示不符）不是刷机步骤错误；不打算在本正式版后继续改功能。

## 这版包含

- 基于 Test 6 R5i；包含 R5b 的自动 APN、R5f 的快速切卡 APN（PIE-safe 钩子）、R5e 起在 provider 内的运营商 UTF-16LE 解码。
- 蜂窝 provider：数据呼叫遇到 `CM_UE_RAT_CHANGE`（QMI error 14 / call reason 3/1014）时自动重拨，最多 3 次；`Current PLMN` 描述为空时按 MCC/MNC 回退；默认 RAT 模式 0x5c 并提供 `NAS 0x34` 回读日志。
- R2 beta3 内核（`6.6.118-android15-8-ace6-r2-daily-root-4k`）的 Wi-Fi 加载清单；复用原厂 ge106 的 45 项清单，模块仍来自设备 `vendor_dlkm`。内核包不包含在这个 recovery 镜像里，刷内核对 `boot` 分区的风险更高，另行决定。
- 保留 OTA、FastbootD、7za、触摸、网络、备份/恢复、Root 管理等原有功能。

## 自动化验证（不是完整硬件验证）

- 主机逻辑测试 54/54、LVGL 模拟界面 55/55、镜像审计 9 项、切卡模拟 240/240。
- CI 记录：<https://github.com/yjysy2004/Ace6-AERA/actions/runs/52227684232>
- 详细变更、构建与踩坑：<https://github.com/yjysy2004/Ace6-AERA/blob/main/docs/Test6-维护记录.md>
- 版本历史：<https://github.com/yjysy2004/Ace6-AERA/blob/main/CHANGELOG.md>

## 已知限制

- 本镜像的 UI 主程序仍是预编译版本；源码里的中文词库/UI 测试修复没有编入本镜像界面。
- 自定义 beta3 内核下 Wi-Fi 模块是否被内核接受，仍需看实机日志（`AERA-wifi: module pack` / `module unavailable`）。
- 完整 AOSP 源码构建与上游合并尚未完成；本版是从 R5e 底包重打包的正式测试版。
- 除上面的已知问题外，其他硬件功能没有逐项在正式版上重新做完整实机验收。

## 不再改动

本版是第一个正式版，发布后不再进行实际功能改动。仓库保留源码、构建脚本、回归测试和维护记录，供后续维护者查阅。
