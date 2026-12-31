## Test7-R5i-combined 镜像检查

SHA-256 `6457a689a3a36918cda51d0a2b96bc5b1f6c0a5e6282a49fe3daae06e8279e7b` · 4260 个条目。文件和配置检查不代表硬件已通过。

- PASS 分区大小、文件清单与逐文件 SHA-256
- PASS 源码覆盖层与镜像一致
- PASS 底包旧触摸与 uwu 网络包已删除
- 自动切卡 APN shim 已应用；APN 助手/脚本来自源码；recovery 主程序来自固定底包加单一 shim。
- PASS 自动切卡 APN shim
- PASS ELF 结构、执行权限与解释器：网络
- PASS ELF 结构、执行权限与解释器：OTA / FastbootD / 7za
- PASS ELF 结构、执行权限与解释器：ADB / sideload / recovery
- PASS A/B、FBE、动态模块分区配置
- PASS 镜像 APN 脚本模拟：默认、双卡、手填、字段缺失

## 待实机 / 未覆盖
- 启动与解密、触摸和指纹；Wi-Fi 驱动/关联、蜂窝注册、真实联网、5G、切卡是否重启及运营商显示。
- USB 枚举、MTP、ADB、FastbootD、实际 OTA 写入、备份恢复和刷写均未执行。
- 未运行 LVGL 全界面或 AOSP 专用测试。不要仅凭本报告刷写或擦除。
