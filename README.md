# Remix mini Android 5.1 Root

仅用于给 Remix mini 建立初始 Android 5.1 root 通道，随后通过 UMS 刷入 Armbian，不建议作为日常系统使用。

- 下一步：[U-Boot / UMS](https://github.com/Mobius-W/remix-mini-ums-uboot)
- 最终系统：[Remix mini Armbian](https://github.com/Mobius-W/remix-mini-armbian)
- 下载：[Release](https://github.com/Mobius-W/remix-mini-android51-root/releases/latest)

## 发布件

`RemixTV_rm1g_v1.8.img`

- 大小：499,491,840 字节
- SHA256：`b055281a9af286c81065e0d0f1a5894e174a37612062656de6e35832d06f7ac4`
- 格式：Allwinner IMAGEWTY，33 项
- Android：5.1，RemixTV v1.8，带 `su` 和 ADB
- 来源：已验证的 RemixTV v1.8 构建产物，独立验收 115/115 PASS

```sh
# 在 Release 下载目录（镜像与 SHA256SUMS 同级）
shasum -a 256 -c SHA256SUMS
# Linux:
sha256sum -c SHA256SUMS

# 若从源码仓库运行，镜像位于 release/ 子目录
(cd release && shasum -a 256 -c ../SHA256SUMS)
```

本发布件与已验证的 v1.8 源镜像逐字节一致，没有重新打包或修改 `sys_config.fex`。Jide 原厂配置中的 `burn_key=1` 必须保持原样；把它改成 `burn_key=0` 会导致 FEL 阶段无法刷入，因此本仓库不提供、也不使用所谓 `burn-key0` 副本。

容器与发布语义校验工具保留在 `tools/imgrepack.py`，可只读检查容器校验和、发布件 SHA256，以及 `[target] burn_key=1`：

```sh
python3 tools/imgrepack.py verify-release release/RemixTV_rm1g_v1.8.img
```

## Windows / PhoenixUSBPro 刷入

1. 安装 PhoenixUSBPro 和 Google platform-tools。
2. 打开 PhoenixUSBPro，点击「固件包」，选择 `RemixTV_rm1g_v1.8.img`，再点「启动」。
3. 盒子断电，用 USB 公对公（A to A）线连接电脑和盒子顶部 USB 口。
4. 插好线后，用针按住 Reset，再插电；听到电脑识别硬件的提示音后松开 Reset。
5. 工具界面先显示 `❌` 时继续等待几秒，变成 `✅` 后下方窗格会开始显示进度条。参考机器 i5-4210M 上约 30 秒刷完，其他机器以实际速度为准。
6. 首次启动后开启 ADB，连接电脑：

```sh
adb devices
adb shell su -c id
```

预期 `uid=0`。若设备弹 root 授权，请允许。

## 已有完整 root

如果设备当前 Android 5.1 已有完整 root，可跳过本仓库镜像，直接进入 [UMS 仓库](https://github.com/Mobius-W/remix-mini-ums-uboot)。

## macOS / Linux

IMAGEWTY 的初始刷写使用 Windows PhoenixUSBPro。macOS 原生没有本项目验证过的一键 Phoenix 流程；Linux 社区虽有 LiveSuit/Wine 路线，但本项目未实机复测。建议在 Windows 完成初始 root，再回到 macOS/Linux 做 ADB → UMS → Armbian。不要把 FEL 直接加载 UMS 当作替代方案。

## 刷后检查

```sh
adb shell getprop ro.build.version.release   # 5.1
adb shell su -c id                          # uid=0
adb shell su -c 'getenforce'                # SELinux 状态
```

确认 root 后，按 UMS 仓库 README 写 sector16 并冷启进入 `UMS disk 0`。

## 回退与风险

本镜像会替换 Android system/bootloader 内容，刷前备份设备现有数据。UMS/Armbian 阶段也会覆盖 eMMC；不要在无备份且未确认目标的情况下执行。后续只使用 UMS 仓库中带哈希的精确 TOC0 文件，不修改 `sys_config.fex`、不重签启动链，也不把全盘擦除当作撤销安全熔丝的方法。

## 致谢

- Jide Remix mini 原厂 Android 5.1 BSP
- [ayufan-pine64/boot-tools](https://github.com/ayufan-pine64/boot-tools)
- [r4nd3l/revived_remix_mini_pc](https://github.com/r4nd3l/revived_remix_mini_pc)
- RemixTV / 当贝社区与 Allwinner 工具链社区
