<div align="center">

# Remix mini Android 5.1 Root

**Initial root image for the Remix mini → UMS → Armbian installation path**

[简体中文](README.md)

![Device](https://img.shields.io/badge/Device-Remix%20mini-0A84FF?style=flat-square)
![Android](https://img.shields.io/badge/Android-5.1-3DDC84?style=flat-square&logo=android&logoColor=white)
![Access](https://img.shields.io/badge/Root%2BADB-verified-2EA043?style=flat-square)
![Host](https://img.shields.io/badge/Host-Windows%20%2B%20PhoenixUSBPro-30363D?style=flat-square)

[Quick start](#quick-start) · [Release files](#release-files) · [Install](#install) · [Verify root](#verify-root) · [Safety](#safety) · [Credits](#credits)

</div>

---

This repository provides a verified Android 5.1 root image for establishing initial root through FEL, then installing the UMS bootloader and Armbian. Skip this step if the device already has complete Android 5.1 root.

Next: [Remix mini U-Boot / UMS](https://github.com/Mobius-W/remix-mini-ums-uboot) → [Remix mini Armbian](https://github.com/Mobius-W/remix-mini-armbian)

> [!WARNING]
> Flashing replaces the existing system. Back up important data first. Keep the published image unchanged, especially Jide's `burn_key=1` setting; do not substitute another image.

## Quick start

1. Download the image and `SHA256SUMS` from [Release](https://github.com/Mobius-W/remix-mini-android51-root/releases/latest).
2. Verify SHA256.
3. On Windows, open PhoenixUSBPro, choose **Firmware package**, and select the image.
4. Leave **Authentication key file** blank. Power off the box and connect the top USB port to the PC with a USB A-to-A cable.
5. Hold Reset while powering on, release it after the PC detects the device, and wait for flashing to complete.
6. Boot normally, confirm ADB root, then continue to [U-Boot / UMS](https://github.com/Mobius-W/remix-mini-ums-uboot).

## Release files

| File | Size | SHA256 |
| --- | ---: | --- |
| `RemixTV_rm1g_v1.8.img` | 499,491,840 bytes | `b055281a9af286c81065e0d0f1a5894e174a37612062656de6e35832d06f7ac4` |

The image contains Android 5.1, root and ADB, and preserves `[target] burn_key=1`.

```sh
shasum -a 256 -c SHA256SUMS   # macOS
sha256sum -c SHA256SUMS       # Linux
```

<details>
<summary><b>Optional: release semantic check</b></summary>

```sh
python3 tools/imgrepack.py verify-release /path/to/RemixTV_rm1g_v1.8.img
```

This also verifies the container checksums and `burn_key=1`.

</details>

## Install

Requirements:

- Windows PC with PhoenixUSBPro installed
- ADB / platform-tools
- USB A-to-A cable and Remix mini
- The Release image and `SHA256SUMS` above

1. Open PhoenixUSBPro, choose **Firmware package**, select the image, and start.
2. Leave **Authentication key file** blank.
3. Power off the box and connect its top USB port to the PC with the A-to-A cable.
4. Hold Reset with a pin while powering on. Release it after the PC detects the hardware or the tool status changes.
5. Wait until PhoenixUSBPro changes from the error indicator to ready, then wait for completion.
6. Boot normally and continue with root verification.

## Verify root

```sh
adb devices
adb shell su -c id
```

Expected output includes `uid=0(root)`. Allow the on-device root prompt if shown. If ADB is unavailable, confirm the USB connection and USB debugging mode first.

Then continue to [U-Boot / UMS](https://github.com/Mobius-W/remix-mini-ums-uboot).

## Safety

Keep the Android Root image and Jide `burn_key=1` unchanged. The verified secure configuration may permanently program the device ROTPK; do not modify the image, substitute another image, or rebuild the signed chain.

## Credits

Jide Remix mini Android 5.1 BSP, the RemixTV and Allwinner toolchain communities, [ayufan-pine64/boot-tools](https://github.com/ayufan-pine64/boot-tools), and [r4nd3l/revived_remix_mini_pc](https://github.com/r4nd3l/revived_remix_mini_pc).

## Support the author

This README was completed by the author's AI assistant. If this project helped you, you are welcome to support the author with the QR code below.

![WeChat Pay QR code](assets/wechat-pay.png)
