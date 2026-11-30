<div align="center">

# Remix mini Android 5.1 Root

**用于建立 Remix mini → UMS → Armbian 安装流程的初始 Root 镜像**

[English](README.en.md)

![Device](https://img.shields.io/badge/Device-Remix%20mini-0A84FF?style=flat-square)
![Android](https://img.shields.io/badge/Android-5.1-3DDC84?style=flat-square&logo=android&logoColor=white)
![Access](https://img.shields.io/badge/Root%2BADB-verified-2EA043?style=flat-square)
![Host](https://img.shields.io/badge/Host-Windows%20%2B%20PhoenixUSBPro-30363D?style=flat-square)

[快速开始](#快速开始) · [发布件](#发布件) · [安装](#安装) · [验证 Root](#验证-root) · [安全边界](#安全边界) · [致谢](#致谢)

</div>

---

本仓库提供经过校验的 Android 5.1 Root 镜像，用于从 FEL 建立初始 Root，随后写入 UMS 引导件并安装 Armbian。设备已有完整 Android 5.1 Root 时，可跳过本步骤。

下一步：[Remix mini U-Boot / UMS](https://github.com/Mobius-W/remix-mini-ums-uboot) → [Remix mini Armbian](https://github.com/Mobius-W/remix-mini-armbian)

> [!WARNING]
> 刷写会替换现有系统，请先备份重要数据。保持发布镜像原样，尤其是 Jide 的 `burn_key=1` 配置；不要替换为其他镜像。

## 快速开始

1. 从 [Release](https://github.com/Mobius-W/remix-mini-android51-root/releases/latest) 下载镜像与 `SHA256SUMS`。
2. 校验 SHA256。
3. 在 Windows 打开 PhoenixUSBPro，选择“固件包”并选中镜像。
4. “认证 Key 文件”保持空白；盒子断电，用 USB A-to-A 线连接电脑与顶部 USB 口。
5. 按住 Reset 再上电，电脑识别到硬件后松开 Reset，等待刷写完成。
6. 正常开机，确认 ADB Root，然后进入 [U-Boot / UMS](https://github.com/Mobius-W/remix-mini-ums-uboot)。

## 发布件

| 文件 | 大小 | SHA256 |
| --- | ---: | --- |
| `RemixTV_rm1g_v1.8.img` | 499,491,840 bytes | `b055281a9af286c81065e0d0f1a5894e174a37612062656de6e35832d06f7ac4` |

镜像包含 Android 5.1、Root 与 ADB，并保留 `[target] burn_key=1`。

```sh
shasum -a 256 -c SHA256SUMS   # macOS
sha256sum -c SHA256SUMS       # Linux
```

<details>
<summary><b>可选：发布语义校验</b></summary>

```sh
python3 tools/imgrepack.py verify-release /path/to/RemixTV_rm1g_v1.8.img
```

该检查同时验证容器校验和与 `burn_key=1`。

</details>

## 安装

所需环境：

- 已安装 PhoenixUSBPro 的 Windows 电脑
- ADB / platform-tools
- USB A-to-A 线与 Remix mini
- 上述 Release 镜像与 `SHA256SUMS`

1. 打开 PhoenixUSBPro，点击“固件包”，选择镜像并启动。
2. “认证 Key 文件”保持空白。
3. 盒子断电，用 A-to-A 线连接顶部 USB 口与电脑。
4. 用针按住 Reset，再插电；听到电脑识别硬件或工具状态变化后松开 Reset。
5. 等待 PhoenixUSBPro 从错误状态变为就绪状态，并等待进度完成。
6. 正常开机，继续验证 Root。

## 验证 Root

```sh
adb devices
adb shell su -c id
```

预期输出包含 `uid=0(root)`。若设备弹出 Root 授权提示，请允许。若 ADB 不可用，先确认 USB 连接与 USB 调试模式。

验证通过后，进入 [U-Boot / UMS](https://github.com/Mobius-W/remix-mini-ums-uboot) 写入 UMS 引导件。

## 安全边界

保持 Android Root 镜像与 Jide `burn_key=1` 不变。已验证的 secure 配置可能永久写入设备 ROTPK；不要修改镜像、替换其他镜像或重建签名链。

## 致谢

Jide Remix mini Android 5.1 BSP、RemixTV 与 Allwinner 工具链社区，以及 [ayufan-pine64/boot-tools](https://github.com/ayufan-pine64/boot-tools)、[r4nd3l/revived_remix_mini_pc](https://github.com/r4nd3l/revived_remix_mini_pc)。

## 支持作者

本 README 内容均由作者的 AI 助手完成。如果这个项目帮到了你，欢迎通过下方二维码支持作者。

![微信收款码](assets/wechat-pay.png)
