# DC_iNextOS —— 定昌 DC_A588（RK3588）的 iNextOS 板级适配仓库

本仓把 [linyueweia/lyw-OS](https://github.com/linyueweia/lyw-OS)（LYT T68M / RK3568，已实机验收）的
**全部工程方法论**平移到定昌 DC_A588（RK3588，8+64G，双千兆 + SATA + USB3 + HDMI IN）：

- **iNextOS 官方构建框架**（`jjm2473/armbian-easepi` @ `easepi-v26.02`）为底座，板级适配层注入；
- **GitHub Actions 云构建**：上游跟踪 → roceos 跟版 → DTB 快验 → 整机构建 → 镜像自证，一条链；
- **权威件/旁证双源交叉**：Archive-DC-A588 的实机跑通 DTS + 板上实际运行 DTB 反编译；
- **CI 自证**：判据脚本单点化（`tools/`），构建产物逐条断言，不给假绿。

```
DC_iNextOS/
├── .github/workflows/build.yml       # 唯一工作流：upstream → roceos → dtb → build
├── config/boards/dc-a588.csc         # 板级配置（family/board/分区表/网络栈/udev/钩子）
├── patch/kernel/rk35xx-vendor-6.1/dt/
│   ├── rk3588-dc-a588.dts(.dtsi)     # 权威件①：Archive-DC-A588 实机跑通 Armbian 6.1.115 的板级 DTS
├── extensions/a588-roceos.sh         # roceos 网页后台 + 更新防护（移植自 t68m-roceos.sh）
├── official-roceos.txt               # roceos 载荷 pin 唯一真源（CI 自动跟版改写）
├── tools/
│   ├── board-parity-check.py         # A588 专属 DTB 判据（64 条，语义绑定 + 合成 DTB 自测）
│   ├── dts-lint.py                   # 板级 DTS 纯文本语法门（秒级）
│   ├── gpt-fix.py                    # GPT 元数据校验/修复（MBR 表时自动跳过）
│   ├── packages-parity-check.py      # 包集合 vs 官方 minimal 口径核对
│   ├── check-roceos.py / roceos-sync.py  # roceos 跟官方在线升级通道
└── docs-ref/
    ├── extracted.dts                 # 旁证②：板上实际运行 DTB 反编译（8448 行）
    └── build-t68m.yml                # T68M 线 CI 母本（参考）
```

## 一、板级事实（全部有出处，勿凭记忆改）

| 项目 | 值 | 出处 |
|---|---|---|
| SoC | RK3588（8 核 + 6TOPS NPU） | 规格书 |
| 内存/eMMC | LP4x 8G + 64G eMMC | 卖家/规格书 |
| eth0 | gmac0@fe1b0000，RTL8211F，`rgmii-rxid` + `tx_delay=0x43` | 权威件 DTS（定昌出厂实测值） |
| eth1 | **RTL8111**，挂在 `pcie2x1l1@fe180000`（域3，bus 0x31） | 权威件 `&pcie2x1l1` + `rtl8111_isolate` pinctrl |
| SATA | **仅 1 路** `sata0@fe210000` | 旁证 DTB（fe220000/fe230000 均 disabled） |
| USB | USB2 host ×2 组 + USB3.0 外置座子（usbhost_dwc3_0@fcd00000）+ Type-C OTG | 旁证 DTB |
| 显示 | HDMI0+HDMI1+DP0/DP1；**HDMI-IN**（hdmirx@fdee0000，预留 256MB CMA） | 权威件 + 旁证 |
| PMIC | RK806 单体，SPI2 attach（`/spi@feb20000/rk806single@0`） | 内核树 rk806-single.dtsi + 旁证 |
| RTC / 音频 | hym8563 / es8388 | 权威件 |
| WiFi | **板载 AP6255**（BCM43455，SDIO mmc@fe2d0000；出厂 DTB 出厂侧 disabled，本仓 bring-up） | 地面真相 extracted.dts L8328 + (2e+) 判据 |
| 4G | mini PCIe 座（走 USB 通道），宿主 `pcie2x1l0@fe170000` | 权威件 + 前期分析 |

## 二、与 T68M 线的关键差异（RK3568 → RK3588 平移要点）

1. **BOARDFAMILY 换 `rockchip-rk3588`**（不是 `rk35xx`）：框架内 RK3568 与 RK3588 共享内核
   patch 目录 `rk35xx-vendor-6.1`（vendor 6.1 = `armbian/linux-rockchip` @ `rk-6.1-rkr5.1`），
   但 family conf、U-Boot、DDR/BL31 blob 走 `rockchip-rk3588.conf`。
2. **U-Boot**：radxa/u-boot `next-dev-v2024.10`，`BOOTCONFIG="rk3588-generic_defconfig"`
   （官方 easepi-r2 同款；RK806 单体布局与 generic 匹配。备选 `rock-5b-rk3588_defconfig`）。
3. **DDR/BL31 blob**：沿用框架默认 `rk3588_ddr_lp4_2112MHz_lp5_2400MHz_v1.18.bin` +
   `bl31_v1.48`（官方 easepi-r2/H88K 同款，A588 无证伪证据，**不擅自换**）。CI 自证内嵌指纹；
   实机若 DDR 训练失败（串口/HDMI 完全无输出）再走 T68M 的"换保守频率 blob"路线。
4. **PMIC 是 SPI attach**（T68M 是 I2C RK809）：断言路径 `/spi@feb20000/rk806single@0`，
   关机句柄同样要求 vendor 前缀写法 `rockchip,system-power-controller`。
5. **第二网口是 PCIe RTL8111**（T68M 是双 GMAC + 双 RTL8125）：udev 用 `KERNELS=="0003:31:00.0"`
   命名 eth1（BDF 从 vendor dtsi 的 `linux,pci-domain=3` + `bus-range 0x30-0x3f` 推导，
   实机核对方式见 TODO-2）。
6. **HDMI-IN 是新增块**：`hdmirx_ctrler` + 256MB CMA 预留随权威件保留（采集栈 rkisp/rkcif
   在 BSP 内核里，v1 不额外调测；显示路径 route_hdmix 全 disabled 与权威件一致）。

## 三、权威件的对齐口径（与官方发布件一致的部分）

- **内核写法**：vendor 6.1 的 `dwmac-rk` 只认 `rgmii-rxid`/`rgmii` + MAC 侧 `tx_delay/rx_delay`；
  `rgmii-id` 在 vendor 分支会把延迟位清零（T68M 线实测丢包 65~90%）。A588 权威件本身就是
  `rgmii-rxid` + `tx_delay=0x43`，与官方写法一致，**保持原样**。
- **EEE：千兆口在 PHY 节点写 `eee-broken-1000t`（只关 1000BASE-T，100M 完全不动）**。
  生效链（vendor 6.1 内核逐行核实）：`phy_device.c:2074 genphy_config_eee_advert()`
  在协商前把该位从 `MDIO_AN_EEE_ADV` 清零 → `phy_init_eee()` 中 `common = adv & lp`
  不含 1000T → `phy_check_valid()` 失败 → EEE 不启用 → 永不进 LPI。
  不关的后果：`stmmac_main.c` 恒以 `rx_clk_runs_in_lpi=0` 调用 `phy_init_eee()`
  （`dwmac-rk.c` 全文 3272 行无该值赋值入口、`stmmac_platform.c` 无同名 DT 属性）
  ⇒ `clk_stop_enable=1` ⇒ PHY 在 LPI 期间停掉 xMII RX 时钟，唤醒竞争失败即静默丢帧
  （carrier 仍 up、协商仍 1000M、错误计数不涨、下级设备自分配 169.254、拔插即恢复）。
  **时间线澄清**：T68M 线 2026-10-17 那条"推翻 EEE 假设"的结论是在**另一台设备**
  （主路由 XCK）上复核得出的；**2026-10-28 已在 T68M 实机推翻**（eth1 EEE active、
  LPI 进出 1568/1570 次、`phy_eee_wakeup_error_n=1`，改判两个 RTL8211F 千兆口全部
  加该属性）。H88K 继承的是 10-28 的定案，本仓与之对齐。CI 正向断言。
  内核树另有 13 个板级 DTS 使用同一写法。
- **eth1 = RTL8111（PCIe 网卡，r8169）**：DT 的 EEE 属性对它无效（不走 phylib）；
  其 ASPM 由驱动自身兜底——`r8169_main.c` 的 `rtl_aspm_is_safe()` 判定芯片未经验证
  即调 `pci_disable_link_state(pdev, PCIE_LINK_STATE_L1)`，不需额外配置。
- **网卡零运行时补丁**：一切在设备树。镜像里不得出现 gmac-delay/eee-off/gpioset 常驻服务。
- **分区表 = MBR**（`IMAGE_PARTITION_TABLE="msdos"`）：根除"镜像 dd 进更大的卡 → GPT 备份头
  失配 → 内核拒表 → Waiting for root device"的坑（T68M 线 2026-10-27 实锤后定案根除）。
- **BUILD_MINIMAL=yes**：官方发布件同口径（`_minimal` 后缀、718 包）；传 no 会装进
  avahi-autoipd / unattended-upgrades 等一批"网口时好时坏"根源包。CI 硬断言文件名与 dpkg 状态。
- **NETWORKING_STACK=none**：官方标准镜像不带 NetworkManager，用
  `ifupdown-ng(networking.service) + istorenext + dnsmasq` 栈。
- **smartmontools 包在、不启用**：官方发布件口径（Debian preset 会在构建期自动 enable，
  eMMC 无 SMART → smartd 必 failed）。csc 钩子删链 + CI 反向断言。

## 四、CI（`.github/workflows/build.yml`，四合一）

```
upstream(比对 easepi-v26.02 HEAD ↔ last-upstream-sha)
   └→ roceos(官方 stable_arm 最新版 → 重建载荷 → 发 release → 改两处 pin)
        └→ dtb(cpp+dtc 编板级 DTB ≈4 分钟 + 64 条判据；红 ⇒ 不开整机)
             └→ build(整机构建 ≈90 分钟 + 镜像自证 + 产物上传)
```

- 手动触发：`workflow_dispatch`，`task=auto|check|build|dtb`；
- 每日 03:00（CST）自动跑：上游无变化且 roceos 无新版 ⇒ 不白烧 90 分钟；
- 镜像自证（全部可复查）：`_minimal` 文件名 / MBR 表 / 内嵌 RK3588 DDR 固件指纹 /
  U-Boot FIT magic / 板级 DTB 64 条 / 更新防护（apt pin + 9 个空壳固件包）/ ttyFIQ0 mask /
  无 NetworkManager + networking·dnsmasq 启用 / 包集合口径 / udev eth0·eth_order /
  `.default-network` / roceos 三服务 + nginx + Flask 栈 chroot 实测导入。
- 产物：`inextos-dc-a588`（`.img.xz` + sha256），retention 14 天。

**刷机**：镜像 `.img.xz` 解压后 `dd` 到 TF 卡（≥8G）即用（MBR 表免修补）；TF 启动验证后再
考虑写入 eMMC。电源 12V/3A，网线接 eth0（gmac0），浏览器访问板子 IP 的 roceos 端口。

## 五、本地构建（与 CI 同口径，四件套缺一不可）

```bash
git clone https://github.com/jjm2473/armbian-easepi build && cd build
# 1) 注入板级
cp <本仓>/config/boards/dc-a588.csc config/boards/
cp <本仓>/patch/kernel/rk35xx-vendor-6.1/dt/rk3588-dc-a588.dts*  patch/kernel/rk35xx-vendor-6.1/dt/
# 2) 载荷 + 扩展
mkdir -p userpatches/overlay userpatches/extensions
curl -fL -o userpatches/overlay/roceos-payload.tar.gz "$(sed -n 's/^payload_url: *//p' <本仓>/official-roceos.txt)"
cp <本仓>/extensions/a588-roceos.sh userpatches/extensions/ && chmod +x userpatches/extensions/*.sh
# 3) 编译（RELEASE/BUILD_MINIMAL/ENABLE_EXTENSIONS 一个都不能少，否则产物口径漂移且不报错）
./compile.sh build BOARD=dc-a588 BRANCH=vendor RELEASE=trixie \
  ENABLE_EXTENSIONS="istorenext,a588-roceos" BUILD_DESKTOP=no BUILD_MINIMAL=yes \
  KERNEL_CONFIGURE=no COMPRESS_OUTPUTIMAGE="sha,img" EXPERT=yes
```

## 六、实机核对清单（TODO，等板子到手逐项关闭）

| # | 事项 | 怎么核对 | 判据落点 |
|---|---|---|---|
| 1 | **WiFi（AP6255）实机验证**：DTS 已 bring-up（&sdio + sdio_pwrseq + ap6255），固件三件套镜像内断言已有 | 刷镜像后 `dmesg | grep -iE 'brcmfmac|wlan'`（应见 `brcmfmac mmc2:xxx: Firmware loaded`）；`nmcli dev` 出 wlan0 | (2e+) 判据 12 条 + 扩展自检固件断言 |
| 2 | **eth1 的 BDF**：udev 用推导值 `0003:31:00.0` | 实机 `dmesg | grep r8169` / `lspci | grep -i rtl8111`，与 udev 规则比对 | `dc-a588.csc` 的 udev 段 |
| 3 | **DDR blob 可用性**：默认 v1.18 是否训练通过 | 上电看串口（uart2，1500000n8）；无输出 ⇒ 走 T68M 路线换 blob | `build.yml` (0) 段指纹断言收紧 |
| 4 | **4G 模块枚举**：mini PCIe 4G 走 USB，落点主机控制器未知 | 插 4G 后 `lsusb`，确认 usb4g 规则是否需要补 | udev 段（v1 未加 usb4g） |
| 5 | **U-Boot defconfig**：generic 是否正常引导 | 首刷看串口 U-Boot banner；异常换 `rock-5b-rk3588_defconfig` | `dc-a588.csc` BOOTCONFIG |
| 6 | **首次真实产物 DTB 夹具**：把 CI 产出的 DTB 存入 `tools/tests/fixtures/`，自测从"合成"升级为"真件+字节篡改" | dtb job 产物 | `board-parity-check.py` selftest |
| 7 | **HDMI-IN 采集栈**：v1 只保证节点使能，rkisp/rkcif 采集链路未调 | v4l2-ctl 实测 | v2 里程碑 |

## 七、与上游的同步口径

- **框架**：`jjm2473/armbian-easepi @ easepi-v26.02`，`last-upstream-sha` 由 CI 自动记录；
  上游变了自动重建。
- **roceos**：跟官方在线升级通道（`update.roceos.com:14380`，arm64 走 `stable_arm`），
  `official-roceos.txt` 是 pin 唯一真源，CI 每日核对自动跟版；扩展里的
  `ROCEOS_PAYLOAD_SHA256` 必须与之一致（CI 双向断言）。
- **内核**：`armbian/linux-rockchip @ rk-6.1-rkr5.1`（vendor 6.1），DTB 快验用的就是这棵树
  的 cpp+dtc —— 与整机构建严格同源。

## 八、方法论出处

全部判据脚本与编排结构移植自 [linyueweia/lyw-OS](https://github.com/linyueweia/lyw-OS)
（LYT T68M 线，2026-10~11 多轮实机验收沉淀：权威件优先级、语义级 DTB 对齐、CI 回读自证、
A/B 对照官方镜像、DDR 固件证据链、MBR 定案、BUILD_MINIMAL/网络栈对齐、roceos 载荷跟版）。
板级事实取自 [AndroidOL/Archive-DC-A588](https://github.com/AndroidOL/Archive-DC-A588)
（实机跑通 Armbian 6.1.115 的 DTS/U-Boot/GPU 驱动存档）与定昌官方资料。
