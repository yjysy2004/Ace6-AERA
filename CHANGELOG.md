# Test7-R5i-combined（2026-12-31）

- 单 rec 合并原厂/stock 与 uwu：一个镜像带两套 ODM HBP5 触摸栈；`system/bin/aera-touch-select.sh` 在 early-init 按 `/proc/sys/kernel/osrelease` 选择（含 `uwu` 用 uwu Android 37 栈，否则原厂栈）；旧 `ktm-touch` 栈删除。
- 网络：动态读取已安装 `vendor_dlkm/system_dlkm`；保留 R2/ge106/UwU load-order；自动切卡 APN 保留；运营商中文映射与其它网络覆盖回退 R5e。
- Root：FinaSU 2.3.0；BakaSU ksud strip；FinaSU/BakaSU ksud 合计 13.22M。
- 构建：overlay/remove 支持；本地/CI 校验；未实机。

# Test7-R5i-touch（2026-12-31）

- 触摸：改用原厂 `/odm` HBP5 单栈（HAL、rc、V2/libolc、`firmware/tp/ktm`、`libtinyxml2.so`、`libunwindstack.so`）；删除旧 `ktm-touchDaemon`/`touchDaemon`/旧 vendor HAL/旧 `ktm-touch` 库和 `init.recovery.ktm-touch.rc`；overlay 清单新增触摸文件并删除底包旧触摸。
- 网络：保留自动按 SIM 切卡的 APN shim/助手/prepare 和 R2 Wi-Fi load-order；撤掉运营商中文映射、我们的 cellular provider/网络脚本覆盖和 uwu 网络包；回到底包 R5e network/provider/Wi-Fi 行为（流量 bug 仍在，等 uwu 修）。
- 分发：本分支只做 R2/stock rec；uwu 版单独分发并使用自己的触摸/网络库。
- 构建：`image-manifest.json` 增加 `remove` 支持；`build.py` 支持 overlay/remove/shim；审计/主机测试/CI 更新。未实机验证。

# Changelog

OnePlus Ace 6 (`PLQ110` / `ktm`) AERA Recovery adaptation.

Test 2/3/4/5 的问题与结论见 `docs/Test2-*`、`docs/Test3-说明.md`、`archive/tools/续做指导.md`；本文件从 Test 6 起按镜像版本记录。镜像不存 git。

## Test 6

### Architecture cleanup — 2026-12-28（`arch-cleanup`，未发布）

- 改为“固定 R5e 底包 + 源码覆盖层 + 单一 recovery shim + 单一清单”：
  - `tools/ktm/image-manifest.json` 统一底包、覆盖层、标签、AVB 和指纹；
  - provider 与 APN 助手由 `tools/ktm/build-native.sh` 从设备树源码编译；
  - 网络脚本和 ge106/uwu/R2 Wi-Fi 加载清单移入 `device/oneplus/ktm/recovery/root/`，镜像审计逐文件比对源码；
  - 保留唯一二进制补丁 `recovery` 切卡 shim（`tools/ktm/sim_apn_shim.py`）；UI 主程序仍为固定底包，不从源码重建。
- `tools/r5f` 改为 `tools/ktm`；`ktm-r5f.yml` 改为 `ktm-image.yml`；旧 Test2/Test3 工具移到 `archive/tools/`。
- 不改变公开 v1.0.0 镜像与 Release；本分支产物名为 `Test6-R5i-arch`，仅供架构验证。
- 分支验证（[run 52275417268](https://github.com/yjysy2004/Ace6-AERA/actions/runs/52275417268)）：host 54/54、UI 55/55、镜像审计 10 项、shim 240/240；云端镜像 SHA-256 `f3d1980e9956a6e6a321d8c70affe32ba369508e7915fa51a02d802bc6af4ccd`（未发布）。

### v1.0.0 — 2026-12-28（首个正式版，对应 Test 6 R5i）

- 镜像 SHA-256：`e9ef900ec1f9709c11f14c63ae9d7c4afd6fa3d3dbfe8cd90c6654b79e0ed69b`
- Release：<https://github.com/yjysy2004/Ace6-AERA/releases/tag/v1.0.0>
- **已知问题（发布时保留，之后不再做实际功能改动）**：
  1. 流量卡网络会在 4G/5G 间频繁跳变，或从 5G 落回 4G；
  2. 界面显示的运营商名称与当前实际流量卡名称可能不符。
- 以 R5i 为内容；详细变化和限制见 `docs/Test6-维护记录.md`。

### R5i — 2026-12-28

- 镜像 SHA-256：`e9ef900ec1f9709c11f14c63ae9d7c4afd6fa3d3dbfe8cd90c6654b79e0ed69b`
- provider SHA-256：`3b70786130562f9a31d9721302bc60f041e05b5a197191a687cb945bb1ca6cb1`
- 蜂窝 provider：WDS Start Network 返回 QMI error 14（`CM_UE_RAT_CHANGE`，call reason 3/1014）时自动等待 2 秒重试，最多 3 次；运营商 `Current PLMN` 描述为空时按 MCC/MNC 回退；RAT 模式默认 0x5c，并在 initial/pre-online/post-bind/post-register 设置和回读；新增 network/radio technology/operator 变化日志。
- 保留 R5h 的 R2 beta3 Wi-Fi load-order；保留 R5e 起的 R5b 主程序 + PIE-safe 切卡 APN 钩子。
- 自动化：240/240 切卡、主机 54/54、LVGL 界面 55/55、镜像审计 9 项。
- [Actions 运行](https://github.com/yjysy2004/Ace6-AERA/actions/runs/52227684232)
- 实机：已作为首个正式版发布；已知问题见上。

### R5h — 2026-12-28

- 镜像 SHA-256：`51c64ae5e042385775c9a21c2bc12658a662b876aff6916ed46cdddc7080dbcf`
- 基于 R5g，新增 `vendor/aera-network/modules/6.6.118-android15-8-ace6-r2-daily-root-4k/load-order.txt`，复用 ge106 的 45 项网络模块清单；适配用户提供的 R2 beta3 AnyKernel3 内核（内核包 SHA `a0167f9b…`，Image SHA `c1959b62…`）。
- 自动化：240/240 切卡、主机 54/54、LVGL 界面 55/55、镜像审计 9 项（含 beta3 Wi-Fi 加载模拟）。
- [Actions 运行](https://github.com/yjysy2004/Ace6-AERA/actions/runs/52218401348)
- 实机反馈：大部分功能正常；卡一连接需重试/切卡、卡二运营商名缺失、5G 易落 4G（原厂/自定义内核均试过）。

### R5g — 2026-12-28

- 镜像 SHA-256：`36a5f09331edaceabe5c61654c9548da695583bfe4a6224ab7a04d677e2f0503`
- R5f 行为 + 云端重编 provider（R5e 的 UTF-16 运营商解码）+ 全套主机/UI 回归；修复中文词库 60 处检查和多个过时 UI 断言（仅源码/测试，未编入预装 UI 主程序）。
- 自动化：主机 54/54、界面 55/55、镜像审计 8 PASS + 1 个预期警告（beta3 清单缺失）。
- [Actions 运行](https://github.com/yjysy2004/Ace6-AERA/actions/runs/52202756000)
- 实机：未单独确认。

### R5f — 2026-12-28

- 镜像 SHA-256：`c2277d51cacf93226eb3a7ce8f92832be3293993831ceac703a8aa3c7051bc7b`
- 基于 R5e，加入 PIE-safe 切卡自动 APN 钩子（调用点 0x93bbc0，代码洞 0xc26820，随机加载基址 240 项测试）。首次使用 GitHub Actions 重打包。
- [首次 Actions 运行](https://github.com/yjysy2004/Ace6-AERA/actions/runs/52193186467)
- 实机：未单独确认。

### R5e — 2026-12-28

- 镜像 SHA-256：`a3231f820a12b09236ebdb8edb64b04265eb4567f0c462c859f62f51821ceadd`
- 回退到 R5b 主程序（移除 R5c 的切卡/运营商钩子）；provider 内做运营商 UTF-16LE 解码；RAT 默认关闭；补充 `libc++_shared.so`。
- 该镜像作为 Release `ktm-base-r5e` 的 `R5e.img`，供 GitHub 工作流重打包。
- 本地审计通过；实机未单独确认。

### R5d — 2026-12-27（失败，勿用）

- 镜像 SHA-256：`6a74c6228630782b5d26426801a808ee185274bd854c815c4f12e19129e7843f`
- R5c + provider 设置 RAT 0x7f（5G 试验）。用户实测仍乱码、网络有问题、点卡二热重启；由 R5c 主程序钩子的 PIE 地址问题导致，R5e 撤掉钩子。

### R5c — 2026-12-27（勿用）

- 镜像 SHA-256：`fe6fda4c7003e0e165c56861eb346d2453707c1a9f0d9f61eaa8e0c3f247ca17`
- R5b + 主程序切卡 APN 钩子 + 运营商名钩子。未实机；钩子有 PIE 绝对地址错误，R5f 重做。

### R5b — 2026-12-27

- 镜像 SHA-256：`4cd3e59dccd34e0c31467533a8d2c7311763fb5bed9becb2e0bc4c22beddf85e`
- 修复 R5 的自动 APN：`sim_id=-1` 时仍能按显示名/运营商/首选 XML 推断，填充 `sys.aera.mobile.auto.apn*` 和空的 `mobile_apn`。
- 用户实机确认：自动 APN 正常。

### R5 — 2026-12-27

- 镜像 SHA-256：`b0875ce56bf65f806a3024944a0839ac142aa3d504e827b923b0cb3819977c27`
- 自动 APN 候选，读取 telephony DB；早期 `sim_id=-1` 导致属性全空。

### R4 — 2026-12-27

- 镜像 SHA-256：`47b4919e64988085425a19fcf0788de1d4b2707d0799742cf4bb9bdb30568ff5`
- R3 + 简中补全（R3 的默认中文已由用户确认）。

### R3 — 2026-12-27

- 镜像 SHA-256：`251906438f639039fc39059a6f07e61a543502178daff0652d64ba730fe08198`
- R2 + TFLite 去重。

### R2 — 2026-12-27

- 镜像 SHA-256：`95cc955980075ed22286ac9139a3a6f7e4234de36ad328f21940e96afb7684c5`
- 修复设备字段覆盖；修正初始挂载、音频和 Wi-Fi 的槽位/就绪等待。

### R6 — 2026-12-28（暂停）

- 镜像 SHA-256：`57547d4cb2440408e61958fb7224ba3791e055ad639145ddc03ba308bb1b7662`
- 不切功能的精简试验；未实机，用户已不再追求 10 MB 余量；不建议使用。
