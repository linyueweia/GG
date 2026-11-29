# lyw-a588 — DC_A588 (Rockchip RK3588) iNextOS 板级适配

在 **定昌 DC_A588 (RK3588)** 上编译 **iNextOS**（iStoreNext，vendor 6.1 内核）镜像。
方法论与工程骨架完全沿用 **lyw-OS（LYT T68M / RK3568）** 的已验证路线。

## 仓库性质（与 T68M 同口径）

| 名称 | 性质 |
|---|---|
| **iNextOS / iStoreNext** | iStoreOS 团队「路由+存储」系统，官方支持 EasePi R1/R2、**Hinlink H88K（RK3588）** 等 |
| **jjm2473/armbian-easepi** | iNextOS 的 ARM 构建框架（fork of armbian/build，easepi-v26.02 分支） |
| **本仓库** | **第三方板级适配层**：为 DC_A588 增加 board conf + 板级 DTS，调用框架云编译。**非官方** |

> 关键有利条件：框架内已有 **H88K（RK3588，同 vendor 6.1 内核）官方对照板**，
> T68M 用过的「同内核树官方板级逐属性对照」方法可直接复用。

## 板级 DTS 的权威件优先级（对齐 lyw-OS 口径）

```
① 权威件  AndroidOL/Archive-DC-A588 — armbian-conf/dc-a588-bsp-dts/rk3588-dc-a588.dts
          （Armbian unofficial 6.1.115 vendor 实机跑通件）
② 旁证    Archive-DC-A588 — dtb-on-board/extracted.dts（板上实际运行的 DTB 反编译）
③ 旁证    Archive-DC-A588 — dtb-from-official-image/rk3588-evb7-lp4-v10.dts（定昌出厂件）
④ 参照    同内核树官方 H88K 板级（框架内 rk3588 vendor 基线，写法基准）
```

**口径：板级硬件以 ① 为准、② 交叉验证；属性写法按 iNextOS 的 RK3588 vendor 6.1 BSP 内核适配。**

## 从 T68M 平移过来的已知坑位清单（每条都要在 DTS 里核对）

| # | 坑位 | T68M 的结论 | A588 的动作 |
|---|---|---|---|
| 1 | USB3 DWC3 父节点 | `usbdrd30/usbhost30` 父节点必须显式 okay，否则 4G/USB3 全灭 | A588 mini PCIe 4G 同样走 USB 通道，必须核对 |
| 2 | GMAC RGMII 写法 | vendor `dwmac-rk` 只认 `rgmii` + `tx_delay/rx_delay`，不认 `rgmii-id` | 取定昌出厂 DTB 实测延迟值 |
| 3 | 关机句柄 | 必须写 `rockchip,system-power-controller;`（带前缀） | 同款核对 |
| 4 | combo PHY 互斥 | pcieXx1 与 sataX 共享 combphy，互斥 | RK3588 3 组 combo PHY，按出厂 DTB 实际状态定 |
| 5 | PHY bifurcation | 双口独立 x1 需 `rockchip,bifurcation;`（无害保留待查） | A588 若走 PCIe 设备则同样适用 |
| 6 | mpp_srv / IP 块 | 只开 vdpu/vepu/rkvdec 不够，必须开 `&mpp_srv` | RK3588 同理（rkvdec/rkvenc/rga/iep/jpegd/rng） |
| 7 | HDMI connector | BSP dw-hdmi 自建 connector，板级不得自造 `hdmi-con` | 同款；`&route_hdmi` 指向正确 VP |
| 8 | AIC8800 固件 | 驱动在镜像里、缺固件；路径大小写双放 | A588 板载 WiFi 若同芯片直接复用 |
| 9 | 分区表 | 用 msdos（MBR），GPT 在大卡上有 `last_usable_lba` 陷阱 | 直接沿用 |
| 10 | 包集合 | `BUILD_MINIMAL=yes`，禁 avahi-autoipd / unattended-upgrades 等 | 直接沿用 |
| 11 | EEE | 千兆口 PHY 节点 `eee-broken-1000t`（按实机复核） | A588 PHY 型号待查（多为 RTL8211F） |

## A588 特有工作项

- **HDMI IN（hdmirx + rkisp/rkcif）**：v1 先 disabled，NAS 功能优先；v2 再开采集栈
- **双 8K HDMI OUT**：`route_hdmi`/`route_hdmi1` 的 VP 绑定按出厂 DTB
- **mini PCIe（4G）**：USB 通道使能 + `vcc3v3_minipcie` 常供（参考 T68M）
- **SATA3.0（带供电）**：确认用的哪组 combphy、与 PCIe 的互斥关系
- **FIT 引导布局差异**：A588 出厂用 FIT（ATF/OP-TEE/U-Boot 打包），Armbian 路线用
  idbloader + u-boot.itb（Archive 仓库已验证），沿用 Armbian 布局，不还原 FIT

## 目录

```
config/boards/dc-a588.csc                    板级配置（TODO：对齐框架 family 名与 H88K csc）
patch/kernel/rk3588-vendor-6.1/dt/           板级 DTS（权威件① 原件已导入，待做 label 映射与属性适配）
extensions/                                  构建扩展（roceos 载荷机制照搬 lyw-OS）
tools/                                       自证工具（从 lyw-OS 移植，parity 断言待改为 A588 判据）
docs-ref/                                    参考件（extracted.dts 等）
.github/workflows/build.yml                  唯一工作流：上游跟踪 / DTB 快验 / 云编译 + 回读自证
```

## 路线图

- [ ] v0：确认框架内 RK3588 family 名 / H88K csc，出 csc + DTS 编译通过（dts-lint 0 error）
- [ ] v1：整机可启动（TF 卡），网口 ×2 + SATA + USB3 + 板载 WiFi 全部识别
- [ ] v1.5：roceos 网页后台注入 + 全套 CI 回读自证
- [ ] v2：HDMI IN 采集、硬解（RKMPP）补齐
- [ ] 实机验证矩阵：串口日志审计 + 与官方 H88K 镜像 A/B 对照（照 T68M 逐项）

## 致谢与来源

- 构建框架：jjm2473/armbian-easepi（easepi-v26.02）
- 板级资料：AndroidOL/Archive-DC-A588
- 方法论模板：linyueweia/lyw-OS（T68M 适配全记录）
