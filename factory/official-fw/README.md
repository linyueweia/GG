# 官方整机固件 DTB 真件（2026-11-30 入库）

来源：业主在云电脑上对 **5 个官方整机固件镜像** 离线解析，全部文件原字节
上传至 `github.com/linyueweia/GG-DTB`（637 对 dtb/dts）。本目录只收录与
DC-A588 / ztl-A588 机型直接相关的运行时真件。

## 与本仓的关系

| 文件 | 机型 / 作用 | 对照价值 |
|---|---|---|
| `05_fnOS_dc-a588.dtb` | **DCZTL DC A588**（fnOS 2026-09-03 整机镜像 BOOT 分区，与本仓基线**同名同源码**） | **同源真值**：与基线 96% 一致，剩余差异见 README §10.9 |
| `05_fnOS_ztl-a588.dtb` | ztl, A588（EVB7 模板机，同镜像 BOOT 库并存） | 旁证：aliases/关键状态与基线一致 |
| `01/02/03_*_rk-kernel.dtb` | **ztl-A588 机型**（EVB1/EVB7 模板，Android/Debian/Ubuntu 官方固件运行时 DTB） | 旁证：`pcie2x1l2` disabled、`sdio` disabled、蓝牙/CAN/看门狗状态与基线一致。**注意它们不是 DC-A588 载板**（model 为 `ztl` 系列），供电轨差异不作数 |
| `05_fnOS_dc-a588.dts` | 上者的反编译源码（11,353 行） | 供逐节点核对 |

## 关键外设状态五方对照（2026-11-30 核）

| 节点 | 基线 | Android | Debian | UbuntuRT | fnOS dc |
|---|---|---|---|---|---|
| `pcie@fe170000`（WiFi 宿主） | okay | okay | okay | okay | okay |
| `pcie@fe180000`（RTL8111） | okay | okay | okay | okay | okay |
| `pcie@fe190000`（mini-PCIe lane） | disabled | disabled | disabled | disabled | disabled |
| `mmc@fe2d0000`（sdio） | disabled | disabled | disabled | disabled | disabled |
| `wireless-bluetooth` | okay | okay | okay | okay | okay |
| `can0` / `rng` / `dmc` / `dfi` | okay | okay | okay | okay | rng/dmc/dfi **disabled**（fnOS 特有） |
| `watchdog@feaf0000` | disabled | disabled | disabled | disabled | disabled |

校验：`sha256sum -c SHA256SUMS`。全量 637 对文件见 `GG-DTB` 仓库（manifest.csv 含逐文件 model/compatible/sha256/来源偏移）。
