## Test7-R5i-combined 镜像检查

SHA-256 `18d0fde4255adb935d6317bff6555256874657b0e643a9dd24c5f2269e4cfcf5` · 4260 个条目。文件和配置检查不代表硬件已通过。

- PASS 分区大小、文件清单与逐文件 SHA-256
- PASS 源码覆盖层与镜像一致
- PASS 底包旧触摸已删除，双触摸栈与选择器已安装
- 自动切卡 APN shim 已应用；APN 助手/脚本来自源码；recovery 主程序来自固定底包加单一 shim。
- PASS 自动切卡 APN shim
- PASS ELF 结构、执行权限与解释器：网络
- PASS ELF 结构、执行权限与解释器：OTA / FastbootD / 7za
- PASS ELF 结构、执行权限与解释器：ADB / sideload / recovery
- PASS A/B、FBE、动态模块分区配置
- Wi-Fi 加载清单：6.6.118-android15-8-ace6-r2-daily-root-4k, 6.6.118-android15-8-ge10635625ae9-abogki577807702-4k, 6.6.142-android15-8-4k-uwu
- R2 beta3 内核 release `6.6.118-android15-8-ace6-r2-daily-root-4k` 复用 ge106 的 45 项加载清单。
- PASS 网络脚本、加载清单与运行库
- PASS 镜像 APN 脚本模拟：默认、双卡、手填、字段缺失
- 触摸自动选择模拟：stock 内核保持原厂栈，uwu 内核复制 uwu Android 37 栈（HAL/V2/libolc/libtinyxml2-v34/配置）；两种内核均通过。
- PASS 触摸自动选择脚本模拟：stock/uwu 内核

## 待实机 / 未覆盖
- 启动与解密、触摸和指纹；Wi-Fi 驱动/关联、蜂窝注册、真实联网、5G、切卡是否重启及运营商显示。
- USB 枚举、MTP、ADB、FastbootD、实际 OTA 写入、备份恢复和刷写均未执行。
- 未运行 LVGL 全界面或 AOSP 专用测试。不要仅凭本报告刷写或擦除。
