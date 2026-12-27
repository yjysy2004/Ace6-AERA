# Test2-cryptofix

针对「冷启动刚进 Recovery 不弹解密页，第二次进才弹」的修复镜像。

## 判断

Test2 日志里第一次进入时出现：

- `Unable to decrypt FBE device`
- `Unable to decrypt with default password.`
- `Decrypt process ended with signal: 6`

随后 `aera-crypto-prepare` 才把 eSE consumer 拉起来。第二次进 Recovery 时时序变了，KEK/Keystore 正常，所以出现解密页。

## 修复

主程序 `Decrypt_FBE_DE` 只有 3 次尝试，间隔原来各 2 ms：

- `usleep(2000)` 两处改为 `sleep(2)`；
- 即失败后等待 2 秒再试，最多多等 4 秒；
- 只改主程序和 `ramdisk-files.sha256sum`，其他文件不变。

## 镜像

- LZ4 版：`Test2-cryptofix/recovery.img`
  - SHA-256：`463353c316aa856903ca454f80ecd71b38f0cde2425e9b96329182d30bcae5be`
- ZSTD 版：`Test2-zstd-cryptofix/recovery.img`
  - SHA-256：`7c09ca7f6211439ad5a548e827441431782e44a6d43bb476ee1c6fbd0846c3dd`
- 100 MiB，无内核，AVB 校验通过。
- 网络仍与 Test2 一样不可用；FinaSU 仍是 2.2.0。

## 验证

刷入后第一次冷启动 Recovery，应直接进入解密页；如果仍不弹，说明 4 秒等待仍不够，或问题不只在 FBE 重试。确认修复后再带回 Test3。
