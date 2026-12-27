# Test2-ese-barrier

保留原始 `/data` 等待，在 `/data` 挂载后等 eSE 就绪的版本。

## 改动

- 主程序 `system/bin/recovery` 保持 Test2 原样，没有改指令。
- 保留 `aera-crypto-prepare` 的 `/data` 等待与 `crypto.ready` 触发。
- 新增 `/system/lib64/libaera_ese_wait.so`，通过 `LD_PRELOAD` 拦截主程序的 `/data` 挂载成功点，以及两个 FBE 重试 `usleep(2000)` 调用点（`0x5e8c1c`、`0x5e8c2c`）。
- `/data` 挂载成功后等 `vendor.aera.crypto.consumers_ready=1` 和 `init.svc.vendor.secure_element=running`，让第一次 FBE 尝试直接成功；重试点仍保留同一等待作为兜底。
- 最多等 5 秒；超时回落到原 `usleep`，不会无限卡住。
- 不再有固定 4 秒等待。

## 为什么用预加载库

当前环境没有 AOSP 构建树，不能重新编译 AERA 主程序；预加载钩子实现了同等屏障，且没有改主程序字节。注意：重试点的调用地址是 Test2 主程序的固定偏移，换 AERA 主程序版本时需重新核对。

## 镜像

- LZ4，100 MiB，无内核。
- SHA-256：`4df7cdbdfe602363ade3fa9f182a5ab8ed71bd31ad6ca968e803cfa92494c630`
- 网络仍与 Test2 相同不可用；FinaSU 仍是 2.2.0。
- 改动文件仅：`init.recovery.service.rc`、`system/etc/init/hw/init.rc`、`system/lib64/libaera_ese_wait.so`、`ramdisk-files.sha256sum`。

## 调试

主程序启动后应生成 `/tmp/aera-ese-wait.log`，可看到：

- `aera-ese-wait preload loaded`
- `/data mounted: waiting for eSE`
- `/data mounted: eSE ready`
- 若进入重试兜底，还会看到 `FBE retry: waiting for eSE` / `FBE retry: eSE ready`
