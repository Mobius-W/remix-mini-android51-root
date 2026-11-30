# Remix mini Android 5.1 Root

Initial root image for the supported Remix mini → UMS → Armbian installation path.
用于建立 Remix mini → UMS → Armbian 支持流程所需的初始 Root。

- Next / 下一步：[U-Boot / UMS](https://github.com/Mobius-W/remix-mini-ums-uboot)
- Final system / 最终系统：[Remix mini Armbian](https://github.com/Mobius-W/remix-mini-armbian)
- Download / 下载：[Release](https://github.com/Mobius-W/remix-mini-android51-root/releases/latest)

## Release / 发布件

`RemixTV_rm1g_v1.8.img` — Android 5.1 with root and ADB.

| Size / 大小 | SHA256 |
|---:|---|
| 499,491,840 bytes | `b055281a9af286c81065e0d0f1a5894e174a37612062656de6e35832d06f7ac4` |

Keep the image unchanged, including Jide's `burn_key=1` configuration.
保持镜像原样，包括 Jide 的 `burn_key=1` 配置。

```sh
shasum -a 256 -c SHA256SUMS   # macOS
sha256sum -c SHA256SUMS       # Linux
```

Optional semantic check / 可选发布语义校验：

```sh
python3 tools/imgrepack.py verify-release release/RemixTV_rm1g_v1.8.img
```

## Requirements / 所需环境

- Windows PC with PhoenixUSBPro installed / 已安装 PhoenixUSBPro 的 Windows 电脑
- USB A-to-A cable and Remix mini / USB A-to-A 线与 Remix mini
- The Release image and `SHA256SUMS` / Release 镜像与 `SHA256SUMS`

## Install / 安装

1. Open PhoenixUSBPro, choose **Firmware package / 固件包**, select the image, then start.
   打开 PhoenixUSBPro，选择“固件包”，选中镜像并启动。
2. Leave **Authentication key file / 认证 Key 文件** blank for this package.
   本固件包的“认证 Key 文件”保持空白。
3. Power off the box. Connect the top USB port to the PC with the A-to-A cable.
   盒子断电，用 A-to-A 线连接顶部 USB 口与电脑。
4. Hold Reset with a pin, then power on. Release Reset after the PC detects the device.
   用针按住 Reset 再上电；电脑识别到硬件后松开 Reset。
5. Wait until PhoenixUSBPro changes from the error indicator to ready, then wait for flashing to complete.
   等待 PhoenixUSBPro 从错误状态变为就绪状态，并等待刷写完成。
6. Power on normally and confirm ADB root.
   正常开机并确认 ADB Root。

```sh
adb devices
adb shell su -c id
```

Expected / 预期：`uid=0(root)`. Allow the on-device root prompt if shown.
若设备弹出 Root 授权提示，请允许。

If ADB is absent, confirm the USB connection and USB debugging mode before continuing.
若没有 ADB，请先确认 USB 连接和 USB 调试模式。

## Continue / 继续

If the device already has complete Android 5.1 root, skip flashing and continue to [U-Boot / UMS](https://github.com/Mobius-W/remix-mini-ums-uboot).
若设备已有完整 Android 5.1 Root，可跳过刷写，直接进入 [U-Boot / UMS](https://github.com/Mobius-W/remix-mini-ums-uboot)。

Flashing replaces the existing system. Back up important data first. The verified secure configuration can permanently program the device ROTPK; do not alter it or substitute a different image.
刷写会替换现有系统，请先备份重要数据。已验证的 secure 配置可能永久写入设备 ROTPK，请勿修改或替换镜像。

## Credits / 致谢

Jide Remix mini Android 5.1 BSP; RemixTV and Allwinner toolchain communities; [ayufan-pine64/boot-tools](https://github.com/ayufan-pine64/boot-tools); [r4nd3l/revived_remix_mini_pc](https://github.com/r4nd3l/revived_remix_mini_pc).
