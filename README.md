# GG —— 定昌 DC_A588（RK3588）的 iNextOS 板级适配仓库

本仓把 [linyueweia/lyw-OS](https://github.com/linyueweia/lyw-OS)（LYT T68M / RK3568，已实机验收）的
**全部工程方法论**平移到定昌 DC_A588（RK3588，8+64G，双千兆 + SATA + USB3 + HDMI IN）：

- **iNextOS 官方构建框架**（`jjm2473/armbian-easepi` @ `easepi-v26.02`）为底座，板级适配层注入；
- **GitHub Actions 云构建**：上游跟踪 → roceos 跟版 → DTB 快验 → 整机构建 → 镜像自证 →
  **自动发布正式 Release**，一条链（零缓存，可重复）；
- **参考基线唯一化（BSP 源码件，非固件提取）**：以 `factory/` 三件套为唯一对照基线，
  取自 `yifengyou/dc-a588-kernel-6.1.115` @ `6990a20` 的
  `arch/arm64/boot/dts/rockchip/` —— 一棵**完整的定昌 BSP 内核树**（含 `dc-a588.sh`、
  `boot.its`、开机 logo），同一份 DTS 在作者的 5.10/6.1 两棵树里逐字节相同。
  它比上一版（第三方仓库里的孤立 DTS 片段目录）可信，但**仍不是从固件镜像里提取的**
  （提交说明自述 `dts from qq group`）—— 是"设计版真值"，不是"flash 里那一份"。
  拿到原厂 Android / Ubuntu / DB12 的 DTB 后用 `tools/reverify-factory.py` 复核（见 10.6）。
  坐标与证据边界见 `factory/SOURCE.md`。至于 `docs-ref/extracted.dts`，连板型都不对
  （实为 EVB7 公版，`model = "Firefly roc-rk3399-pc PLUS"`），只作节点路径参考；
- **CI 自证**：判据脚本单点化（`tools/`），构建产物逐条断言，不给假绿。

> **与 GF 仓的边界：两套系统，不是「同一系统的两个适配」**
>
> | | **GG（本仓）** | **GF** |
> |---|---|---|
> | 产物 | **iNextOS** —— 从 `jjm2473/armbian-easepi` 框架**整机构建**的 Debian/Armbian 派生 Linux | 官方 **飞牛 fnOS** 基镜像 + 三件替换（u-boot / DTB / fnEnv.txt） |
> | 根文件系统 | 本仓自己构建（Armbian rootfs + `roceos` 载荷） | 飞牛官方镜像自带，**不重做** |
> | 内核 | `linux-rk35xx-vendor` **6.1**（vendor 树） | `unifreq/linux-6.18.y`（**飞牛体系**，可在线更新） |
> | 包集合 | 按官方 minimal 口径核对（`packages-parity-check.py`） | 飞牛官方源，不介入 |
> | 引导 | Armbian `BOOT_SCENARIO` → `boot.scr` | 飞牛 `bootflow → boot.scr → fnEnv.txt` |
> | 更新通道 | `roceos` 跟版（`roceos-sync.py`） | fnOS 在线更新 |
>
> 两仓**唯一共享的是板级事实**（同一块 DC-A588、同一份规格书与引脚坐标），
> DTB 节点路径可互相取证；**内核相关属性必须各按自己的内核树裁定**，不得互抄。
> 典型例子：GPU `compatible` 在 GG 是 `arm,mali-bifrost`（vendor 6.1 = kbase），
> 在 GF 是 `rockchip,rk3588-mali-csf` + `arm,mali-valhall`（6.18 走 panthor）——
> 这不是"两仓口径不一致"，是**两个内核的 of_match 本来就不一样**。

```
GG/
├── .github/workflows/build.yml       # 唯一工作流：upstream → roceos → dtb → build
├── config/boards/dc-a588.csc         # 板级配置（family/board/分区表/网络栈/udev/钩子）
├── factory/                          # 对照基线三件套（只读 + SHA256SUMS；坐标见 SOURCE.md）
├── patch/kernel/rk35xx-vendor-6.1/dt/
│   ├── rk3588-dc-a588.dts(.dtsi)     # 板级 DTS = 定昌 BSP 交付件 + 本仓 bring-up/加固（逐项注明）
├── extensions/a588-roceos.sh         # roceos 网页后台 + 更新防护（移植自 t68m-roceos.sh）
├── official-roceos.txt               # roceos 载荷 pin 唯一真源（CI 自动跟版改写）
├── tools/
│   ├── board-parity-check.py         # A588 专属 DTB 判据（105 条，语义绑定 + 合成 DTB 自测 42/42）
│   ├── factory-parity-audit.py       # 基线件 DTB vs 构建 DTB 全树语义审计（硬红必须 0）
│   ├── reverify-factory.py           # 拿到原厂 DTB 后一条命令判断哪些结论要翻案（见 10.6）
│   ├── pin-map-audit.py              # 引脚级逐脚对照（A 类漏接 / B 类挪用 / C 类功能错位）
│   ├── dts-lint.py                   # 板级 DTS 纯文本语法门（秒级）
│   ├── gpt-fix.py                    # GPT 元数据校验/修复（MBR 表时自动跳过）
│   ├── packages-parity-check.py      # 包集合 vs 官方 minimal 口径核对（含 aggregation.py L89-91 官方机制说明）
│   ├── spec-pins-crosscheck.py       # 规格书 V04 逐脚 ↔ 实编译 DTB（不依赖基线）
│   ├── console-rootfs-gate.py        # /chosen·stdout-path·fiq-debugger 复合门禁
│   ├── verify-image-gate.sh          # 镜像层启动/挂根闭环（boot.scr↔UUID↔fstab↔WiFi 固件）
│   ├── check-roceos.py / roceos-sync.py  # roceos 跟官方在线升级通道
└── docs-ref/
    ├── extracted.dts                 # ⚠️ EVB7 公版 DTB 反编译（8448 行），非本板出厂件，仅查节点路径
    └── build-t68m.yml                # T68M 线 CI 母本（参考）
```

## 一、板级事实（全部有出处，勿凭记忆改）

> 出处写「出厂 DTB / 基线」的行，其结论强度取决于 `factory/` 是否确为原厂件 ——
> 当前基线是**定昌 BSP 源码件**（可信度较高但仍非固件提取，见 10.6）。
> 出处写「规格书 / 实测 / 独立推断」的行不受影响。

| 项目 | 值 | 出处 |
|---|---|---|
| SoC | RK3588（8 核 + 6TOPS NPU） | 规格书 |
| 内存/eMMC | LP4x 8G + 64G eMMC | 卖家/规格书 |
| eth0 | gmac0@fe1b0000，RTL8211F，`rgmii-rxid` + `tx_delay=0x43`；PHY 节点 `eee-broken-1000t`（关 1000T EEE，见第三节） | 权威件 DTS（定昌出厂实测值）+ 本仓主动加固 |
| eth1 | **RTL8111**，挂在 `pcie2x1l1@fe180000`（域3，bus 0x31） | 权威件 `&pcie2x1l1` + `rtl8111_isolate` pinctrl |
| SATA | **仅 1 路** `sata0@fe210000` | 出厂 DTB（fe220000/fe230000 均 disabled） |
| USB | **USB 3.0 ×2（外置 A 座 `usbhost3_0` + OTG 口 `usbdrd3_0`，后者 `dr_mode=host` + `extcon=<&u2phy0>`）+ USB 2.0 排针 ×4**；DTS 里第三个 USB3 控制器 `usbdrd3_1` 无外部连接器，供 mini-PCIe 4G 模组。全树无 fusb302；**板上无 Type-C**，规格书与官网参数页全文均无此字样 | 定昌规格书 + 官网参数页 + 出厂 BSP dtsi + 本仓 DTB 逐控制器核对 |
| 显示 | **HDMI OUT ×2（8K）+ HDMI-IN（4K）**已使能；`dp0`/`dp1` 控制器虽 `okay`，但规格书与官网均未列 DP 口，且与 USB3 共用 `usbdp_phy0/1` ⇒ 按「无 DP 口」理解；LVDS×1 / eDP×2 / MIPI DSI×1 硬件有接口但 DTS 未使能 —— **本项目不用（不接本地屏）**，见第六节 TODO-10 | 定昌规格书 + 出厂 DTB |
| M.2 NVMe | **板上没有 M.2 座子（实板确认）**，所以原厂用 `#if 0` 注释掉 `pcie3x4@fe150000` 与 `pcie30phy@fee80000`（`dts:609-620`）是对的，两者 `disabled` 保持不动 | 实板确认 + 出厂 BSP dts 逐行 + DTB 实查 |
| PMIC | RK806 单体，SPI2 attach（`/spi@feb20000/rk806single@0`） | 内核树 rk806-single.dtsi + 出厂 DTB |
| RTC / 音频 | hym8563 / es8388 | 权威件 |
| WiFi | **板载 AP6275P = PCIe WiFi 模组（不是 SDIO）**：宿主 `pcie2x1l0@fe170000`（域 2，出厂就是 `okay`，带 `reset-gpios=GPIO1_PB4`(PERST#) 与 `rockchip,skip-scan-in-resume`）⇒ **出厂即可用，本仓不动**。`wifi_chip_type` 逐字节保留 BSP 原串 `ap6275p` | 模组手册（P=PCIe / S=SDIO）+ 出厂 DTB 控制器状态 + 蓝牙引脚反证（见 10.7） |
| SYS LED | `work_led` = **GPIO3_B7 / ACTIVE_HIGH / heartbeat**（`/leds/work`，定义在 dtsi）。GPIO4_B0 在本板上是 `vcc5v0-host` 的 5V 使能，**不是** LED | 定昌 BSP dtsi `leds` 节点；本仓另有三份独立 dtsi 逐字节一致佐证 |
| 4G | mini PCIe 座（**走 USB 通道**，`usbdrd3_1`）；该槽的 PCIe lane 是 `pcie2x1l2@fe190000`（域 4，出厂 `disabled`，保持不动） | 定昌 BSP + 出厂 DTB + 规格书 6.1.26 |
| 风扇 | **两路，均已实测**：5V 风扇 `vcc5v0-fan`（`GPIO4_A5` 高有效、boot-on+always-on）插上即转；12V 风扇 `pwm3`（`GPIO3_A2`，pwm3m1）经 `pwm-fan` 调速，曲线 **16℃ 起转 / 42℃ 全速**（`cooling-levels` 100/140/180/215/255，`temp-trips` 16/23/30/37/42℃）。厂商原值是 50~70℃ 五段，按业主要求改 | 2026-12-04 实机取证：`gpio-5 (vcc5v0-fan) out hi`、`hwmon0 pwm1` 可写并随温变化 |
| 电源轨（GPIO 使能） | **出厂有两条 GPIO 使能的负载开关**：`vcc-3v8-4g`（GPIO3_B4，4G/mini-PCIe 3.8V）与 `vcc5v0-host`（GPIO4_B0，USB Host 5V），均 boot-on + always-on；`vcc-3v3-sd-s0` 是纯固定 3.3V（TF 卡，无 GPIO）。`fan-regulator` / `vcc3v3-pcie` 出厂确实没有，判据按「必须不存在」反向锁定 | 定昌 BSP dtsi/dts 逐行 + 基线 DTB 全树 |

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

## 四、CI（`.github/workflows/build.yml`，四合一 + 自动发布）

```
upstream(比对 easepi-v26.02 HEAD ↔ last-upstream-sha)
   └→ roceos(官方 stable_arm 最新版 → 重建载荷 → 发 release → 改两处 pin)
        └→ dtb(cpp+dtc 编板级 DTB ≈1-2 分钟 + 75 条判据 + 原厂全树审计；红 ⇒ 不开整机)
             └→ build(整机构建 1h25m~1h50m + 镜像自证 + 自动发正式 Release)
```

- 手动触发：`workflow_dispatch`，`task=auto|check|build|dtb`。
  **只要会走到构建（auto / build），就先强制过 DTB 快验**——`task=build` 曾因条件只放行
  `auto|dtb` 而跳过整个快验（2026-11-29 修复），等于 75 条判据（含 gmac0 PHY 的
  `eee-broken-1000t` 断言）一条不跑就进整机，网口修复没有任何兜底。
- **零缓存策略（2026-11-29 定案，勿再加回）**：全仓不使用任何 `actions/cache`，
  连 `docker/setup-qemu-action` 的 binfmt 镜像缓存也关闭（`cache-image: false`）。
  原因是一处必挂的设计缺陷：框架源码目录是 **git worktree**，
  `cache/sources/<git>/<ref>/.git` 只是指向 `cache/git-bare/<git>/.git/worktrees/<ref>/`
  的**指针文件**；只缓存 `sources` 而漏掉 `git-bare`，恢复到新 runner 后指针必然悬空，
  框架检出时（`lib/functions/general/git.sh:153 fetch_from_repo`）直接
  `exit 43: Bare repo worktree gitdir not found`，且框架没有重建 worktree 的自愈分支。
  实测带缓存那次（r7）1h25m、与全量编译几乎相同——增量收益≈0，失败率却是 100%
  （首次 save 前缓存里还没有 u-boot worktree，故第一次能过、第二次必挂）。
  工作流另留一道「断言构建目录为干净状态」的守卫：检出后若仍有 `cache/sources`
  或 `cache/rootfs` 就删除，杜绝半残目录被复用。
- 每日 03:00（CST）自动跑：上游无变化且 roceos 无新版 ⇒ 不白烧 90 分钟。
- **自动发布正式 Release**：构建 + 镜像自证全绿后，把 `.img.xz` + 两个 sha256 直接发布为
  **正式 Release（非 prerelease）**，tag `dc-a588-<UTC日期>-r<run_number>`（同名 tag 重跑用
  `--clobber` 覆盖）。发布前四重预检（三件套存在且非空 / ≤2GiB 单资产上限 /
  `.sha` 与实际镜像 `sha256sum -c` 一致 / 三件套同目录），发布后**回读三件资产**逐一按
  basename 比对，缺一即红。所有 `gh` 调用显式带 `-R $GITHUB_REPOSITORY`
  （工作区根不是 git 仓库，缺省会 `fatal: not a git repository`）。
- 镜像自证（全部可复查）：`_minimal` 文件名 / MBR 表 / 内嵌 RK3588 DDR 固件指纹 /
  U-Boot FIT magic / 板级 DTB 79 条 / 原厂全树审计硬红 0 / 更新防护（apt pin + 9 个空壳固件包）/
  ttyFIQ0 mask / 无 NetworkManager + networking·dnsmasq 启用 / 包集合口径 / udev eth0·eth_order /
  `.default-network` / roceos 三服务 + nginx + Flask 栈 chroot 实测导入。
- 产物：`inextos-dc-a588`（`.img.xz` ≈800MB + 双 sha256），Artifacts 保留 14 天；
  Release 资产永久保留。

**刷机**：镜像 `.img.xz` 解压后 `dd` 到 TF 卡（≥8G）即用（MBR 表免修补）；TF 启动验证后再
考虑写入 eMMC。电源 12V/3A，网线接 eth0（gmac0），浏览器访问板子 IP 的 roceos 端口。

## 五、本地构建（与 CI 同口径，四件套缺一不可）

> 缓存口径差异（重要）：CI 一次性 runner 上**必须零缓存**（原因见第四节）；
> 本地在同一路径反复构建时 `build/cache` 可以保留复用，worktree 指针不会悬空，
> 增量编译有效。不要把 CI 的做法与本地混用。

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
| 1 | **WiFi 实机验证**：模块为 AP6275P（PCIe），出厂 `pcie2x1l0` 已 okay，**DTS 不需要改**；只剩固件是否匹配 | `lspci -nn | grep -i 43ec`（应见 `14e4:449d` 一类 Broadcom PCIe WLAN）；`dmesg | grep -i brcmfmac` 应打印 `brcmfmac43752-pcie` 加载；`ip link` 出 wlan0 | (2e)/(2e+) 判据 + 镜像固件断言（`brcm/brcmfmac43752-pcie.bin`） |
| 2 | **eth1 的 BDF**：udev 用推导值 `0003:31:00.0` | 实机 `dmesg | grep r8169` / `lspci | grep -i rtl8111`，与 udev 规则比对 | `dc-a588.csc` 的 udev 段 |
| 3 | **DDR blob 可用性**：默认 v1.18 是否训练通过 | 上电看串口（uart2，1500000n8）；无输出 ⇒ 走 T68M 路线换 blob | `build.yml` (0) 段指纹断言收紧 |
| 4 | **4G 模块枚举**：mini PCIe 4G 走 USB，落点主机控制器未知 | 插 4G 后 `lsusb`，确认 usb4g 规则是否需要补 | udev 段（v1 未加 usb4g） |
| 5 | **U-Boot defconfig**：generic 是否正常引导 | 首刷看串口 U-Boot banner；异常换 `rock-5b-rk3588_defconfig` | `dc-a588.csc` BOOTCONFIG |
| 6 | **首次真实产物 DTB 夹具**：把 CI 产出的 DTB 存入 `tools/tests/fixtures/`，自测从"合成"升级为"真件+字节篡改" | dtb job 产物 | `board-parity-check.py` selftest |
| 7 | **HDMI-IN 采集栈**：v1 只保证节点使能，rkisp/rkcif 采集链路未调 | v4l2-ctl 实测 | v2 里程碑 |
| 8 | **SYS LED**：`work_led` = GPIO3_B7 / ACTIVE_HIGH / heartbeat —— **⚠️ 该脚与触摸屏 RST 同脚**（规格书 6.1.15 与 DTS `gt911 reset-gpio` 都写 GPIO3_B7）。`i2c5` 出厂 disabled，眼下不冲突；一旦启用触摸，LED 会持续翻转触摸复位脚 | 上电后看板上 SYS 灯是否心跳闪烁；`cat /sys/class/leds/work/trigger` 应为 `[heartbeat]`。**若灯不亮 ⇒ 说明这块板的 LED 不在 GPIO3_B7**（dtsi 的 leds 是 RK 模板残留，见 10.7） | (2i) 判据 4 条 |
| 11 | ~~GPIO 排针 IO1 与 WiFi 抢同一个脚~~ —— **已关闭**：2026-11-30 撤回 `&sdio` bring-up（WiFi 实为 PCIe 的 AP6275P），`GPIO3_A0` 回到 IO1 空闲可用 | `spec-pins-crosscheck.py` 现报 IO1/IO2/IO3/IO4 全部 ✅ 空闲 | 判据 (2e+) 已反向锁定「sdio 主控必须 disabled」 |
| 12 | **USB1(OTG) VBUS 使能脚二义性**：规格书 6.2 表写 `GPIO1-A4-D`，而 BSP 把 `GPIO1_A4` 用作 `rtl8111_isolate`（`pcie2x1l1` 的 pinctrl-0，上拉） | 实测：在 Linux 里 `gpioset` 翻转 GPIO1_A4，同时看 OTG 口 VBUS 电压与 `lspci` 里 RTL8111 是否掉链路。谁响应，规格书 6.2 表就对应哪一边 | `spec-pins-crosscheck.py` 报 ⚠️ |
| 13 | **ADC1 被音量键占用**：规格书 6.1.14 的 4pin 口第 1 脚 = ADC1（1.8V 模拟输入），而 dtsi 的 `adc-keys` 占 `saradc ch1`，把不同电压解成 vol-up/vol-down/menu/back。**这块板只有电源键、升级&复位键、BOOT 键三种（规格书按键表），没有音量/菜单/返回键 ⇒ `adc-keys` 是 RK 参考板模板残留** | 外部往 ADC1 加电压会被解成按键。若要用外部 ADC，把 `adc_keys` 置 `disabled` 释放 ch1，功能上无损失（那四个键不存在） | `spec-pins-crosscheck.py` 报 ℹ️ |
| 9 | ~~**风扇**：接口无 GPIO 使能（出厂 DTS 无 fan 节点）~~ —— **已关闭**：2026-12-04 实机确认两路风扇都在——5V 走 `vcc5v0-fan`(GPIO4_A5) 常开、12V 走 `pwm3`(GPIO3_A2)+`pwm-fan` 调速（16℃起转/42℃全速）。出厂 DTS 无 fan 节点是因为厂商把风扇控制放在别的板型/别处，不代表本板没硬件 | `verify-a588-dts.sh` 断言 `vcc5v0-fan` 常开 + `pwm-fan` 在位 + `pwm3` okay |
| 10 | ~~屏与摄像头接口未使能~~ —— **本项目不需要（无显示/视觉需求）**：LVDS×1、eDP×2、MIPI DSI×1、双 MIPI 摄像头在原厂 DTS 里全是 `disabled` | 业主已确认本机不使用本地屏与摄像头，输出走 HDMI；这四项不作交付要求。将来要用再从 RK3588 EVB 参考 DTS 搬屏参与 sensor 配置 | 不排期 |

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
板级事实取自**定昌 BSP 交付的出厂设备树**（`factory/`，来源
[yifengyou/dc-a588-kernel-6.1.115](https://github.com/yifengyou/dc-a588-kernel-6.1.115)
@ `6990a20` 的 `arch/arm64/boot/dts/rockchip/`，坐标见 `factory/SOURCE.md`）
与规格书 V04；[AndroidOL/Archive-DC-A588](https://github.com/AndroidOL/Archive-DC-A588)
提供 U-Boot/GPU 驱动存档与 EVB7 参考树（后者不可作出厂依据，见第十节）。

## 九、构建可靠性实锤（2026-11-29，按此口径维护）

| 现象 | 根因 | 处置（已落地） |
|---|---|---|
| Release 发布后自证报红，但资产其实齐全（r6） | 回读用带目录的 `build/output/images/x.img.sha` 去比资产 basename | 逐件取 `basename` 比对；三用例干跑（含逐字节复现原错误）验证 |
| 构建 4m33s 挂掉：`Bare repo worktree gitdir not found` + `exit 43`（run 46261130264 / r8） | 缓存了 worktree（`cache/sources`）却漏掉其指针目标（`cache/git-bare`）；框架检出无自愈分支 | **移除全部 actions/cache**（含 binfmt 镜像缓存）+ 干净状态断言 + 结论写入工作流文件头 |
| `task=build` 手动构建时 DTB 快验被跳过（run 46262854164） | dtb job 的 `if` 只放行 `auto|dtb` | 条件加 `build`；任何会构建的入口都必须先过 105 条判据 |
| 同方案 H88K 固件 1.4G、DC 仅约 800M | `BOARD_FIRMWARE_INSTALL="-full"` 拉入 `armbian-firmware-full`（1.2GB） | HH 仓改为空值走精简 `armbian-firmware`（923MB），与官方 minimal 口径一致 |
| 千兆口静默丢包（carrier up、协商 1000M、错误计数不涨） | vendor 6.1 `stmmac` 恒以 `rx_clk_runs_in_lpi=0` 调 `phy_init_eee` ⇒ LPI 停 xMII RX 时钟 | eth0 PHY 节点加 `eee-broken-1000t`；105 条判据正向断言 + 原厂审计白名单注明依据 |
| DTS 基线三次翻车，白跑三轮构建（2026-11-29） | ① 先把 EVB7 公版 DTB 当出厂真值（`model` 都不是本板）；② 换成第三方适配版的孤立 DTS 片段，它把 LED 覆写成 GPIO4_B0、删了 4G/USB 电源轨、还塞了板上没有的 fusb302；③ 最终以定昌 BSP 内核树为准 | 三轮全部推翻重写；`pin-map-audit.py` 逐脚对照 + 正反断言 + `reverify-factory.py` 挡"自己验自己"；详见第十节 |
| dtb 快验报 350 条硬红，本地同命令 0 条（run 46271662688） | 快验那条手写 `dtc` 漏了 `-@`，丢 348 个 `/pinctrl/*` 组；此前对照件是 EVB7 也缺组，两边对等所以一直没暴露 | 快验 `dtc` 补 `-@`；审计工具加"节点数骤降"体检；详见 10.5 |
| **刷完固件进不了系统**：HDMI 停在 `(initramfs)` 急救 shell、两个网口零流量、`192.168.100.1` 打不开、串口到 `Starting kernel ...` 后一字不差全静默（2026-11-30 实机，屏幕取证） | ① 原厂 DTS `/chosen/bootargs` 硬编码 `root=PARTUUID=614e0000-0000`（RK Android SDK 占位值）。U-Boot 的 fdt fixup **只在 `/chosen` 没有 bootargs 时**才写入环境变量值，于是 boot.scr 拼好的 `root=UUID=<根分区>` 被整行盖掉 → 内核拿占位 PARTUUID 挂根 → `ALERT! PARTUUID=614e0000-0000 does not exist. Dropping to a shell!` → 系统**从未进入 systemd**（所以网络/后台/网口全是死的，不是网络配置问题）。② `fiq-debugger` 仍 `okay` 且内核 `CONFIG_FIQ_DEBUGGER=y` ⇒ 它独占 uart2 注册成 `ttyFIQ0`，`console=ttyS2,1500000` 静默失效 ⇒ 内核接手的日志一个字都到不了串口 | 删 `/chosen/bootargs`，改 `stdout-path = "/serial@feb50000:1500000n8"`（主线 rk3588-evb 同款）；`fiq-debugger` 置 `disabled`；新增 CI 门禁「`/chosen` 无 bootargs + stdout-path 在位 + fiq-debugger=disabled」；原厂审计白名单逐条登记依据（10.10） |

> 维护原则：这八条都是"看起来绿、其实没验证"或"必挂但只在第二轮出现"的坑，
> 改动 CI 编排时逐条对照；判据与口径只改 `tools/` 下的脚本，工作流文件不复制字面量。

## 十、DTS 基线溯源与全量对齐（2026-11-29 第三次定案；改 DTS 前必读）

### 10.1 当前基线：定昌 BSP 源码件（`yifengyou` @ `6990a20`）

| 项 | 值 |
|---|---|
| 位置 | `yifengyou/dc-a588-kernel-6.1.115` → `arch/arm64/boot/dts/rockchip/` |
| Commit | `6990a20860ca028490e7563eb17ac30c83518b98`（2025-07-08） |
| 来源性质 | **定昌 BSP 内核树里的板级文件**，不是从固件镜像提取的（提交说明自述 `dts from qq group`） |
| 三件套 | `dts` 887 行 / 20,554 B；`dtsi` 538 行 / 9,028 B；`dtb` 276,752 B / 1,536 节点（本仓重编） |
| model | `DCZTL DC A588`，compatible `dcztl,dc-a588` / `rockchip,rk3588` |
| 为什么比上一版可信 | ① 完整内核树：`dc-a588.sh`（板级构建脚本）、`boot.its`、开机 logo、标准 dt 目录；② 同一份 DTS 在其 5.10 与 6.1 两棵树里逐字节相同；③ 全文无 `fusb302` / `vbus5v0_typec` / `sdio_pwrseq` 等第三方 bring-up 段落 |
| 证据上限 | 它是"设计版真值"，不是"flash 里那一份"。厂商发布时可能另改（改 model、关功能、动分区） |
| 采用状态 | **2026-11-30 定案**：业主指定以本仓库 DTS 为出厂基线。此后 dts/dtsi 只做「基线全文 + 末尾声明增强」，不再换锚点 |

完整坐标、下载方式、SHA-256、复现命令：`factory/SOURCE.md`。

**独立交叉验证（2026-11-30 补）**：业主另提供一份全网搜集件
`a588-dts-full-survey.zip`，其 `rockchip/` 下两份 DTS 与本仓 `factory/` 基线
`cmp` **逐字节相同**（`dts` SHA `4b6fcd9f…e20ae1`、`dtsi` SHA `ff68833e…7ddb3d`），
且标注来自 `yifengyou/dc-a588-kernel-5.10.110` —— 与 6.1.115 是**两条独立内核分支**，
所持板级 DTS 却一致，等于把 10.1 表格第②条从"仓库自述"升级为"跨分支实测"。
材料留档在 `factory/ohos-crosscheck/`（`COLLECTION-NOTES.txt` 为搜集件原说明）。

同一搜集件里的 `reference-ohos/` 是**另一条独立技术路线**（Puiching-Memory 的
OHOS 适配）拿其构建 dtb 与厂商固件 dtb 反编译做的逐节点比对，四条结论中三条
与我们的判断互相印证、一条明确排除：

| OHOS 路线独立比对 | 与我们的结论 |
|---|---|
| 19 项共有 GPIO 属性（含 `pcie@fe170000` reset=`GPIO1_B4`、`pcie@fe180000` reset=`GPIO4_A2`、`leds/work`=`GPIO3_B7`）**逐项一致** | 印证 WiFi/RTL8111 复位脚、SYS LED 脚位；不是单一仓库的自证 |
| `/sdio-pwrseq`（`GPIO0_C4`）被标为"SDIO 已禁用，属残留" | 印证 10.8 撤回 `&sdio` 的判断 |
| "第二网口是 PCIe2x1L1 上的 RTL8111，不是 GMAC1；GMAC1 未引出、disabled" | 印证全仓无 `gmac1`、eth1 走 pcie2x1l1 |
| 厂商侧 `/fan-regulator`（`GPIO4_A5`）—— OHOS 比对对象是 EVB7 模板 | **采信并已补节点**：实机证明 GPIO4_A5 就是本板 5V 风扇的供电使能，本仓补了 `vcc5v0-fan`（曾按规格书 V04 误判为"参考板残留"，2026-12-04 推翻） |

注意这份搜集件的说明也写明：定昌官网从未公开完整内核 SDK，网传 DTS 均为从出厂
dtb 反编译或早期 BSP 提取移植 —— 所以它**不构成"原厂签名源码"证据**，只是
"多方收敛到同一份事实"的旁证；基线"设计版真值、非 flash 实件"的证据上限不变。

### 10.2 两次翻车史（这条比结论更值钱）

| 轮次 | 当时认定的「出厂真值」 | 因此做错的改动 | 怎么发现的 |
|---|---|---|---|
| 第 1 轮 | `docs-ref/extracted.dts`（`AndroidOL/Archive-DC-A588` 的 `dtb-on-board/`） | 补 `fan-regulator` 与 `vcc-3v8-4g` / `vcc5v0-host` / `vcc3v3-pcie` / `vcc-3v3-sd-s0` 五条轨；LED 从 GPIO4_B0 改到 GPIO3_B7 | 根节点 `model = "Firefly roc-rk3399-pc PLUS"` —— 那是 **RK3588 EVB7 公版**，连板型都不对 |
| 第 2 轮 | `linyueweia/DC-A588` → `armbian-conf/dc-a588-bsp-dts/` | 反向回退上面五项；LED 改成 GPIO4_B0/timer；`rng` 从 okay 删成 disabled；`hdptxphy_hdmi0` 改成 `hdptxphy0`；保留板上没有的 `fusb302` | 那是**孤立片段目录**，没有内核树上下文，无法区分原厂与适配者改动 |
| 第 3 轮（当前） | `yifengyou/dc-a588-kernel-6.1.115` @ `6990a20` | 全部推翻重来：LED 回 GPIO3_B7/heartbeat、4G/USB 两条轨恢复、`rng` 回 okay、删掉 fusb302 整段、`dwc3_0` 回 host+extcon | 完整 BSP 内核树 + 5.10/6.1 双树逐字节一致 |

**教训**（三条，只写在文档里不够，已落到脚本中）：

1. 任何"出厂件"先看根节点 `model` / `compatible`，板型不对立刻作废；
2. 只有 DTS、没有内核树 ⇒ 不知道哪些是原厂、哪些是适配者改的，不能当基线；
3. **"一致"不能靠"自己跟自己比"** —— `reverify-factory.py` 现在先比 SHA-256，
   输入就是基线件时直接判"自证无效"，不再输出"可升格为真值"。

### 10.3 当前对齐结果（本仓 vs 基线 DTB）

```
[audit] 原厂 1536 节点 vs 本仓 1536 节点
[结论] ✅ 硬红 0，bring-up 1，属性差异 0，仅原厂 0，仅本仓 0
```

| 维度 | 结果 |
|---|---|
| 节点 | 仅原厂 **0**；本仓多 **0** 个实体节点（`/sdio-pwrseq` 已随 SDIO bring-up 一并撤回） |
| 属性 | 原厂使能节点的属性**逐项一致**；差异只有三条、全部是本仓声明并登记白名单的增强/有意改动：`eee-broken-1000t`（千兆口静默丢包加固）、`/chosen` 的 `bootargs`（删除，交给引导器）与 `stdout-path`（新增，指向 uart2@1500000），后两条见 10.10 |
| 引脚 | A 类（该接没接）**0**；B 类（新增/挪用）**0**；C1 类（功能错位）**0**；C2 类 **0**（`GPIO0_C4` 的 pwrseq 复用已随 SDIO 撤回） |
| 板级判据 | **105/105**，判据自测 **42/42** + `console-rootfs-gate --selftest` **3/3** |
| 白名单 | 节点级 **3 条**（`/wireless-bluetooth`、`/serial@febb0000`：本项目不用蓝牙，有意关闭原厂使能节点；`/fiq-debugger`：使能会独占 uart2 使 ttyS2 失效，见 10.10）、前缀级 0 条、属性级 **3 条**（`eee-broken-1000t`、`/chosen` 的 `bootargs` 与 `stdout-path`），逐条写明理由 |

### 10.4 六道门（改 DTS 后必须全过，CI 已按此编排）

```bash
# ⓪ 基线件没被动过
cd factory && sha256sum -c SHA256SUMS && cd ..

# ① 板级判据（语义绑定，合成 DTB 自测负例）
python3 tools/board-parity-check.py --selftest
python3 tools/board-parity-check.py build/board.dtb

# ② 全树语义审计（基线 dtb vs 本仓 dtb；硬红必须 0）
python3 tools/factory-parity-audit.py factory/rk3588-dc-a588.dtb build/board.dtb

# ③ 引脚级逐脚对照（A 类漏接 / C1 类功能错位必须 0，C2 类必须登记）
python3 tools/pin-map-audit.py factory/rk3588-dc-a588.dtb build/board.dtb

# ④ 规格书引脚核对（不依赖基线，直接对官方规格书 V04 求值；见 10.7）
python3 tools/spec-pins-crosscheck.py build/board.dtb

# ⑤ 控制台/挂根门禁（/chosen 无 bootargs、stdout-path 在位、fiq-debugger 未独占 uart2）
python3 tools/console-rootfs-gate.py --selftest
python3 tools/console-rootfs-gate.py build/board.dtb

# ⑥ 镜像层：启动/挂根闭环（← 2026-12-01 新增，前五道门全绿也保证不了这一条）
sudo tools/verify-image-gate.sh out/<镜像>.img
# CI 里等价写法（复用已挂载目录，避免同一 loop 重复挂载）：
#   sudo tools/verify-image-gate.sh --mounts /mnt/ib /mnt/pr
```

前 ①~③ 都是「本仓 vs 基线」，**基线错则三道门一起错**。④ 用官方规格书的逐脚定义表
直接对 DTB 求值，是唯一能发现「基线本身与实物不符」的一道。已登记的 2 处已知取舍
（OTG VBUS 脚二义、CAM4 SYNC1 被摄像头供电占）写在脚本 `SPEC_PINS` 的 `known` 字段；`--strict` 可把它们也当红，用于定期复核白名单。

⑤ 是 2026-11-30 刷机挂根事故后新增的**硬门**（见 10.10）：它不看基线、只看产物 DTB 本身 ——
`/chosen` 里只要出现 `bootargs` 就会盖掉引导器生成的 `root=`，`fiq-debugger` 只要 okay 就会
把 `ttyS2` 顶掉。这两条都是"本地编译全绿、刷到板上直接进不了系统"的故障，必须由机器守。

⑥ 是 2026-12-01 新增的**镜像层**门，回答的是另一类问题：DTB 语义对 ≠ 板子能起来。
它把四件事钉在一起 —— `boot.scr` 是否真的读 `armbianEnv.txt`、`armbianEnv.rootdev`
是否等于 p2 的**真实文件系统 UUID**、`/etc/fstab` 的 `/` 项是否与之一致（或干脆没有）、
内核/initrd/dtb/`/sbin/init`/`/lib/modules`/`/lib/firmware` 是否齐全。
顺手把 AP6275P 的 bcmdhd 固件软链用 `stat -L` 验目标体积，防止指到 20 字节的转发占位还判绿。
GF 线就是在这类问题上翻过车（`PARTUUID=614e0000-0000 does not exist → (initramfs)`）：
DTB 105 条全绿、镜像自证全绿，板子照样停在急救 shell。

### 10.4.1 镜像层自证覆盖清单（`tools/verify-image-gate.sh`）

| # | 断言 | 失败即意味着 |
|---|---|---|
| ① | 分区表非 GPT（保护 MBR 0xEE） | 写卡后 GPT 备份头错位，内核严格时不出分区节点 |
| ② | `boot.scr` 在位且正文引用 `armbianEnv.txt` | u-boot 读不到 rootdev，回落到默认/空 |
| ③ | `armbianEnv.txt`: `fdtfile` 指本板 dtb；`rootdev=UUID=<p2 实盘>` | 挂了别的板 DTB，或换介质后 UUID 对不上 |
| ④ | dtb 在且 `fdtget model` 非空 | dtb 是空壳或别的板 |
| ⑤ | `Image`/`vmlinuz` + `uInitrd`/`initrd.img` 在 | u-boot 无内核可引导 |
| ⑥ | `/sbin/init` 可执行、`/lib/modules` 非空、`/lib/firmware` 非空 | 根挂上了也起不来服务/无驱动 |
| ⑦ | `fstab` 的 `/` 为空或 `= UUID=<p2 实盘>` | 写死 `/dev/mmcblkX` → 换介质进 emergency |
| ⑧ | `ap6275p/fw_bcmdhd.bin` >100KB、`nvram.txt` >1KB（`stat -L`） | bcmdhd 固件加载失败 → WiFi 不可用 |

### 10.5 编译 DTB 必须带 `-@`（这条踩过）

vendor 树的 pinctrl 节点带 `/omit-if-no-ref/`，`dtc` 不加 `-@` 会把没有被 label
引用的组整段丢弃：**1537 → 1189 节点，少 348 个 `/pinctrl/*`**。拿真实出厂件
（1,536 节点，含这 348 组）去比对，会一次性炸出 350 条硬红。

- RK 内核 Makefile 的 `dtc_cmd` 自带 `-@`，**正式构建产物一直是完整的**；
- 但 CI 的 dtb 快验是手写 `dtc`，**2026-11-29 就漏了这个 `-@`**（run 46271662688
  实锤：审计对象换成真实出厂件后报 350 条红，本地带 `-@` 是 0 条）。此前用 EVB7
  的 `extracted.dts` 当对照件，两边都缺组，所以这个洞一直没暴露。已补齐；
- `factory-parity-audit.py` 有体检：本仓 DTB 节点数骤降时直接提示"dtc 没加 `-@`"。

本地复现口径：

```bash
cpp -nostdinc -I include -I arch/arm64/boot/dts/rockchip -undef -D__DTS__ \
    -x assembler-with-cpp arch/arm64/boot/dts/rockchip/rk3588-dc-a588.dts -o /tmp/b.dts
dtc -@ -I dts -O dtb -o /tmp/b.dtb /tmp/b.dts
```

### 10.6 基线的证据边界与复核通道（采用已定案，边界保留备用）

基线是 BSP 源码件，**我们依然没有原厂 Android 12 / Ubuntu / DB12 固件镜像里的
DTB**，所以「本仓与出厂一致」的成立范围必须写清楚。采用已定案（10.1），
本节只界定**每条结论的强度**，不再作为选择依据：

| 结论 | 独立证据 | 依赖基线 | 若基线错 |
|---|---|---|---|
| ~~风扇接口只有电源、无 GPIO 控制~~ **（2026-12-04 推翻）** | 实机取证：`gpio-5 (vcc5v0-fan) out hi` + `pwm3/pwm-fan` 调速生效；规格书 V04 只画了 VCC/GND，漏了使能脚与 PWM | 否 | 已改：`vcc5v0-fan` + `pwm-fan` 进 DTS |
| 板载 WiFi 走 **PCIe** 不走 SDIO | ① 模组型号 AP6275P：P=PCIe（同系列 AP6275S 才是 SDIO 3.0）；② 出厂 DTB 里 `pcie2x1l0@fe170000` 就是 `okay`，带 PERST# 与 `skip-scan-in-resume`；③ 反证：SDIO m1 要 A0~A5 六根，而原厂蓝牙 uart8_m1 已占 A2~A5，同一 PCB 不可能两者都在 | 否 | 不受影响（若实机无 wlan0，按 10.7 的复核路径改回 SDIO 并同时关蓝牙） |
| 网口 RGMII 引脚 / EEE 修复 | 与基线件、EVB7 三方一致；实机网络栈已验证 | 否 | 不受影响 |
| SYS LED = `GPIO3_B7` / ACTIVE_HIGH / `heartbeat` | 三份独立 dtsi（本基线、unifreq 存档、本仓）逐字节一致 | 部分 | LED 不亮或状态显示错 |
| `vcc-3v8-4g` / `vcc5v0-host` 两条 GPIO 轨存在 | 同上三份一致；引脚与规格书 4G/USB 供电相符 | 部分 | 4G 模组或 USB Host 口不上电 |
| `rng` okay / `vepu` disabled | 基线单方 | **是** | TRNG 退化到软件熵池（不影响启动） |
| `aliases` mmc0/mmc1/mmc2 序号 | 基线单方（mmc2 由内核树 `rk3588-linux.dtsi` 提供） | **是** | 有 udev/by-path 兜底 |
| `dwc3_0` = host + `extcon`、无 fusb302 | 基线单方 + 官网「USB OTG 接口」 | **是** | OTG 口按 host 用；板上无 Type-C，不存在角色翻转需求 |

最坏后果是**功能缺失，不是硬件损坏**。这也是当前取"跟随 BSP 源码件"而不是
"按 EVB7 补齐"的理由：后者会让同一个 GPIO 被两个消费者争用（LED 翻转触摸屏复位脚），
是更差的一侧。

复核通道：

```bash
python3 tools/reverify-factory.py 原厂.dtb                          # 与基线的争议项
python3 tools/reverify-factory.py 原厂.dtb --board build/board.dtb  # 再加与本仓的全树审计
```

输出：真件 `model` / 节点数 / SHA-256 → 与基线在 LED、电源轨、`vepu`·`rng`、mmc
序号上的逐项差异 → 与本仓的硬红/仅出厂/仅本仓 → 「哪几条判据要改、改成什么」。

- 差异 **0** 且实机日志佐证（LED 心跳、USB 5V、4G 供电、TF 识别）⇒ 基线升格为
  已证实真值，删掉 `factory/SOURCE.md` 第四节；
- 有差异 ⇒ 按提示改 `patch/.../rk3588-dc-a588.dts` 与 `board-parity-check.py`
  的 (2i)/(2j) 组，再跑 10.4 的三道门。

提取原厂 DTB 不用解包工具，按 FDT 魔数扫即可（`extract-dtb.py` 支持
`update.img` / `boot.img` / rootfs / 整卡镜像 / gzip 内嵌）；板子能启动时最快：

```bash
cat /sys/firmware/fdt > /tmp/factory.dtb
```

### 10.7 规格书引脚级核对（2026-11-30 新增；这条不依赖基线）

10.3~10.6 的三道门，全部是「本仓 DTB vs 基线 DTB」。基线本身错的话，三道门一起错。
所以补第四道：**拿定昌官方规格书的接口定义表，直接对 DTB 求值**。

| 项 | 值 |
|---|---|
| 依据 | `factory/DC-A588-V04-spec.pdf`（官方 V04，V1.0 / 2024-05-24，22 页）第六章 |
| 覆盖 | 6.1.1~6.1.26 共 26 个接口 + 6.2「USB 口对外供电说明」的 6 个口 |
| 工具 | `python3 tools/spec-pins-crosscheck.py build/board.dtb [--verbose] [--json]` |
| 退出码 | 0 = 无冲突；1 = 有冲突；2 = 解析失败 |

原理图（SCH/PCB）定昌**不公开**，要签 NDA 找商务拿；三个官方渠道的下载区都只有
规格书/结构图/固件/屏参等 13 项，没有硬件图纸（查证过程记在 `factory/SOURCE.md` 第七节）。
规格书第六章的逐脚表覆盖全部对外连接器，对 DTS 而言**比原理图更直接**——原理图多的
只是内部网络（HUB 型号、屏供电跳线拓扑），不影响设备树。

**这一道门抓出 3 处冲突，其中 1 处已在 2026-11-30 关闭**：

| # | 规格书说 | DTB 实际 | 性质 |
|---|---|---|---|
| 1 | GPIO 排针 **IO1 = GPIO3_A0**（6.1.16） | ~~`sdiom1-pins` 占 A0~~ → 现为**空闲**（SDIO bring-up 已撤回） | ~~真实资源冲突~~ **已关闭**：`spec-pins-crosscheck.py` 现报 IO1 ✅ |
| 2 | **USB1(OTG) VBUS = GPIO1-A4-D**（6.2） | `/pcie@fe180000` 的 `rtl8111-isolate` 占 GPIO1_A4（上拉） | **二义性**：同一根脚两个身份。需实测（翻转 A4 看是 OTG 供电变还是网卡掉链路） |
| 3 | CAM4 同步 **SYNC1 = GPIO2_C4**（6.1.10） | `/vcc-mipidcphy0-regulator` 占 GPIO2_C4 | 摄像头本项目不用，仅留档 |

另有两处**不在规格书表内、但同样要留意**：

1. 规格书 ADC1（4pin 口第 1 脚）与 dtsi 的 `adc-keys`（音量键，`saradc ch1`）共用同一通道 —— 外部往 ADC1 加电压会误触发音量键。
2. ~~开 WiFi 会顶掉蓝牙 RTS~~ —— **已关闭**：撤回 SDIO 后不存在争用，且蓝牙已整体关闭。顺带更正一处判读：`uart8_m1` 的 TX/RX/CTS/RTS 分别占 **A3/A2/A5/A4**，也就是说蓝牙四条线把 SDIO m1 的 D2/D3/CLK/CMD 全覆盖了 —— 这正是「本板 WiFi 不可能是 SDIO」最硬的反证。

**顺带把 6.2 表解出来的两件事写进文档**（此前只能靠推理）：

- **4 个 2.0mm-4P 座全部挂在 USB HUB 芯片上**（6.2 表：USB3~USB6「不可控 / HUB / 共用 2.5A」）。
  这就是「DTS 里 2 组 USB2 控制器，面板上 4 个座」的答案 —— 不需要 4 组控制器，HUB 一扩四。
  供电常开、软件关不掉，是这块板的既有设计，不是缺陷。
- **GPIO 排针四根脚的确切编号**（6.1.16）：IO1=`GPIO3_A0`、IO2=`GPIO3_B3`、
  IO3=`GPIO3_B2`、IO4=`GPIO1_D6`。注意 **IO4 在 1.8V 域**，其余三根 3.3V，
  接 5V/3.3V 外设前必须确认电平，否则打穿 SoC。

**完全对上的部分**（说明 BSP 在这几处是准的，可以放心）：

| 功能 | 规格书 | DTB |
|---|---|---|
| 红外接收 | GPIO3_D5 | `pwm11m3-pins` = GPIO3_D5 ✅ |
| 触摸 INT | GPIO3_C3 | `gt911 touch-gpio` = GPIO3_C3 ✅ |
| 触摸 SDA / SCL | GPIO3_D0 / GPIO3_C7 | `i2c5m0-xfer` = GPIO3_D0 / GPIO3_C7 ✅ |
| 触摸 RST | GPIO3_B7 | `gt911 reset-gpio` = GPIO3_B7 ✅（但与 LED 撞脚，见 TODO-8） |
| 调试串口 | 串口 2 = `ttyS2` | `&uart2`（本仓增强①）✅ |
| TTL 串口 | 串口 0 / 3 / 7 = `ttyS0/3/7` | `uart0` / `uart3` / `uart7` ✅ |
| 背光 PWM | 0–5V 输出 | `pwm14` m0 = GPIO3_C2 ✅ |
| CAN | CANH/CANL 4pin | `can0` okay ✅（收发器在板上，座子存在）|
| 4G | 52P mini-PCIe，EC20 / ME909S | `usbdrd3_1`（USB 通道）+ `pcie2x1l2`（PCIe lane，出厂 disabled）✅ |

> **这一节的意义**：前六节证明"我们和基线一致"，本节证明"规格书和我们一致"。
> 两条线交叉，才敢说这台机器的接口是对的。任何一条单独成立都不够。

### 10.8 WiFi 是 PCIe、驱动是 bcmdhd、蓝牙关闭（2026-12-01 修正驱动与上电两处）

**结论**：板载 WiFi 走 **PCIe**，出厂 `pcie2x1l0@fe170000` 就是 `okay`，DTS 不需要为 WiFi 做任何事；
本仓原「增强②」（`&sdio` + `sdio_pwrseq`）**已撤回**；蓝牙按项目需求**关闭**（原厂是 okay）。

为什么必须撤回（三条独立证据，任一条都足以推翻原判断）：

1. **型号即接口**：BSP 里的 `wifi_chip_type="ap6275p"`，AP6275 系列里 **P = PCIe、S = SDIO 3.0**
   （同一颗 BCM43752，两种封装接口）。官方固件名也分成 `brcmfmac43752-pcie.bin` / `-sdio.bin` 两套。
2. **出厂 DTB 自己说了**：三个 2x1 控制器是 `l0@fe170000`（域 2，`okay`，带 `reset-gpios=GPIO1_PB4`
   与 `rockchip,skip-scan-in-resume`）、`l1@fe180000`（域 3，RTL8111）、`l2@fe190000`（域 4，`disabled`，
   给 mini-PCIe 4G 座留的 PCIe lane，4G 实际走 USB）。`skip-scan-in-resume` 是 Rockchip WiFi-PCIe 的专用写法。
3. **反证最硬**：`uart8_m1` 把蓝牙的 TX/RX/CTS/RTS 放在 **GPIO3_A3 / A2 / A5 / A4**，而 SDIO m1 要
   **A0~A5 六根全占**。原厂把 `uart8` 设成 `okay` 并启用流控，说明 A2~A5 已接给 BT UART ——
   同一块 PCB 上不可能再把这四根接给 SDIO。所以本板 WiFi 只可能是 PCIe。

另外，「`/pinctrl/sdio/sdiom1-pins` 出厂在树里」**不能**当证据：SoC 的 pinctrl dtsi 是全量编入的，
348 个引脚组无论用不用都在。

**改动**（都在增强段，原厂 887 行未动）：

```dts
&wireless_wlan      { keep_wifi_power_on; };   /* ⑤ 2026-12-01 新增，见下 */
&uart8             { status = "disabled"; };   /* 蓝牙 UART 主机侧 */
&wireless_bluetooth { status = "disabled"; };  /* bluetooth-platdata */
```

**收益**：释放 `GPIO3_A2/A3/A4/A5` 与 `GPIO0_C6/C5/A0`；`GPIO3_A0`（排针 IO1）从「被 SDIO_D0 占」
变回**空闲可用**，可拿去做硬盘活动灯；少一个常驻驱动。**代价**：无蓝牙（见下）。

#### 10.8.1 2026-12-01 修正：WiFi 原本**不可能**起来（两个独立缺陷）

上一版把「DTS 不动」当成了「不用做任何事」。逐行核对 vendor 6.1 源码后有两个硬缺陷：

**缺陷一：没人拉 WL_REG_ON。** `net/rfkill/rfkill-wlan.c` 的 probe 末尾只有
`if (pdata->wifi_power_remain) rockchip_wifi_power(1);`，而 `wifi_power_remain`
只由 DT 属性 `keep_wifi_power_on` 置位（L572-576）；该驱动**不注册 rfkill 核心**，
所以没有 unblock 回调；另一条上电路径 `/sys/class/rfkill/rfkill-wlan/wifi_power`
是 Android HAL 写的，Debian 用户态无人写它。
⇒ 原厂 DTS 没有该属性，**GPIO0_C4 恒低，模组内部 LDO 不启动**，`lspci` 根本看不到设备。
修法：⑤ 段补 `keep_wifi_power_on;`（驱动原生开关；GF 线是 6.18 无此驱动，用
regulator-fixed，两仓属性名不同，不要互抄）。

**缺陷二：brcmfmac 不支持这颗芯片，bcmdhd 的固件路径又是错的。**
- `brcmfmac/pcie.c` 的 `brcmf_pcie_fwnames[]` 共 21 项（43602 … 4371/4378/4355），
  **没有 43752**。所以 `brcm/brcmfmac43752-pcie.*` 在这个内核里是死文件，
  即使 PCIe 枚举到也只会 `unsupported chip`。
- 真正通道是 `CONFIG_BCMDHD_PCIE=y`，固件路径编译期写死为
  `/lib/firmware/ap6275p/fw_bcmdhd.bin` 与 `.../nvram.txt`；
  而 armbian-firmware 实际提供的是 `fw_bcm43752a2_pcie_ag.bin` 与
  `nvram_AP6275P.txt`（`nvram_ap6275p.txt` 只是内容为 `"nvram_AP6275P.txt"` 的
  **转发占位**，20 字节）。名字对不上 ⇒ bcmdhd 固件加载失败 ⇒ 设备被 bcmdhd
  占住、brcmfmac 也接不了 ⇒ WiFi 永久不可用。
- 修法：扩展脚本在 `lib/firmware/ap6275p/` 内建两条软链（不改 armbian-firmware，
  升级不会覆盖），并在扩展自检与镜像自证里用 `stat -L` 验**目标体积**
  （固件 >100KB、nvram >1KB），防止指向占位文件还判绿。

**这正好解释厂商飞牛为什么 WiFi 开不了**：同一颗 vendor 6.1 内核、同一份固件目录，
同样的两个缺陷。不是硬件坏。

**实机验证（刷完直接跑）**：
```bash
lspci -nn | grep -i broadcom          # 有 14e4:xxxx 才说明上电成功
dmesg | grep -iE "bcmdhd|bcmpcie"     # 看固件加载是否 failed
ip link | grep wlan0
```

**如果上电后仍无设备**：查 `dmesg` 的固件加载路径，而不是回头改 SDIO ——
本板的 WiFi 总线是 PCIe 这一点，上面三条证据已经钉死。

**蓝牙为什么仍然关**（不是"不需要"，是"当前口径下做不完整"）：
规格书写了 BT 5.0，但本仓要开蓝牙缺三样东西，且都会破坏现有口径：
① 内核 `CONFIG_RFKILL_BT` 未编（`bluetooth-platdata` 节点无人上电 BT_REG_ON）；
② `CONFIG_BT_HCIUART_BCM=y` 只在有 serdev 子节点时才自动绑，而 BSP 用的是
   platdata + `hciattach` 老路；
③ 包集合必须与官方 minimal 一致（CI 有硬断言），装 `bluez`/`hcitool` 会直接红。
⇒ 现状是「硬件在、DTS 关、用户态无工具」，代码里三处都写明了原因。
要开就得同时改内核 config + 加包 + 写 systemd 服务，属于换口径，需要单独决策。

### 10.9 官方固件真件交叉验证（2026-11-30；GG-DTB 真值库入库）

业主在云电脑上解析 **5 个官方整机固件**（Android 12 / Debian 12 / Ubuntu 22.04-RT /
Ubuntu 24.04-QT6 / fnOS-Armbian，2025-09 ~ 2026-09），得 **637 对 dtb/dts 真件**
（`github.com/linyueweia/GG-DTB`，manifest.csv 含逐文件 sha256 与镜像内偏移）。
与 DC-A588 直接相关的运行时真件已入库 `factory/official-fw/`。

**这是"flash 里那一份"级别的证据**——10.6 所述证据上限（"设计版真值、非 flash
实件"）就此关闭。结论：

**① 一致（基线判据全部被官方固件证实）**：三个 2x1 PCIe 控制器状态（l0=WiFi okay /
l1=RTL8111 okay / l2=mini-PCIe lane disabled）、`sdio` disabled、`wifi_chip_type=ap6275p`、
蓝牙 `uart8+wireless-bluetooth` okay、`can0` okay、watchdog disabled、TF/eMMC/aliases
mmc0/1/2 序号——**五个真件（含 ztl 三个机型）逐项与基线相同**。WiFi 走 PCIe 的
判断（10.8）得到官方固件直接佐证。

**② 基线单方保留、fnOS 特意关闭（本仓不动，理由如下）**：

| 差异 | fnOS dc-a588 | 本仓基线 | 处置理由 |
|---|---|---|---|
| `vcc-3v8-4g` / `vcc-3v3-sd-s0` / `pinctrl/4g` / sdmmc `vmmc-supply` | 整段删除 | 保留 | fnOS 2026-09 清理了 4G/SD 供电轨；本项目不用 4G，但删除会破坏「基线 887 行零改动」口径，且保留无害（轨无人消费不动作）。**已登记为已知差异** |
| `rng` / `dmc` / `dfi` | disabled | okay | 其余 4 个固件全部 okay；fnOS 关闭疑为整机省电调优。TRNG/DDR 变频对软路由有益，保留 |
| `usbdrd3_0` `dr_mode` | `otg`（无 extcon） | `host` + extcon | OTG 口在本项目当 USB3 盘位用，host 固定最稳；ztl 三固件为 otg+extcon |

**③ 公共树版本差异（非板级，忽略）**：fnOS 基于 Armbian 6.1.84 树，自带
`/chosen`、`/fiq-debugger`、`optee`、`ramoops`、`drm-logo`、usbdp typec 属性等
公共头演进节点；`minidump`×3 为 Android 专属残留。这类差异 18 条已在
`factory-parity-audit` 中按类别归档，不进硬红。

**复核命令**：

```bash
python3 tools/factory-parity-audit.py factory/rk3588-dc-a588.dtb \
    factory/official-fw/05_fnOS_dc-a588.dtb
```

### 10.9.1 官方 EasePi R2 件：那是「另一台机器」，只作反例基线（2026-12-01）

> **口径先说清**：本仓构建的是 **iNextOS**（`jjm2473/armbian-easepi` @ `easepi-v26.02`
> 框架的 Debian/Armbian 派生 Linux OS），**不是飞牛 fnOS**。fnOS 只在两处出现，
> 且都只是**素材来源**：`factory/official-fw/05_fnOS_*.dtb`（对照基线）与
> GG-DTB 仓的 `05_fnOS_Armbian_20260903/`（DTB 提取件目录）。两者都只提供
> 「原厂把这块板配成什么样」的证据，不构成本仓的产物形态，也不代表本仓跑过 fnOS。

GG-DTB 仓 `05_fnOS_Armbian_20260903/` 提取件里，`BOOT:/dtb/rockchip/` 下**并列存在**
`rk3588-dc-a588.dtb` 与 `rk3588-easepi-r2.dtb`，后者 `model = "EasePi R2"`。
并列存在只是「同一份镜像同时预置了多块板的件」，**不等于本板在用 R2 那份**。
R2 是 iNextOS 官方支持的 4×2.5GbE 软路由，**不是本板**：

| 项 | 官方 EasePi R2 | 本板 DC-A588（规格书 + 定昌 BSP） |
|---|---|---|
| 板载千兆 `gmac0@fe1b0000` | **disabled** | **okay**（eth0 就是它） |
| SATA | `fe220000` / `fe230000` okay，`fe210000` disabled | **只有 `fe210000` okay** |
| WiFi | `ap6255` + SDIO（`mmc@fe2d0000` okay） | `ap6275p` + PCIe（`pcie2x1l0`，规格书 WiFi6 802.11ax） |
| 网口形态 | 4 个 PCIe 网口（`eth_order` 0001~0004） | 双千兆 = gmac0 + RTL8111(PCIe 域3) |
| NPU | 带 `npu@fdac0000` / `npu@fdad0000` 分核节点 | 单节点三核（`npu@fdab0000`，reg 覆盖三核） |
| GPU | `rockchip,rk3588-mali-csf` + `arm,mali-valhall` | vendor 6.1 是 kbase：`arm,mali-bifrost` |

**照抄 R2 会同时关掉本板的板载千兆和 SATA0**，并把 WiFi 按 SDIO/AP6255 去找
（本板是 PCIe/AP6275P）—— 也就是说，抄错不是「少个功能」，而是把本板的主网口和
主存储一起摘掉。所以 R2 件在本仓的角色是**反例基线**，不是权威件。

已落成硬门禁（`board-parity-check.py` 第 (2l) 组 6 条）：gmac0 必须 okay、
`SATA0@fe210000` 必须 okay、`sata@fe220/230` 不得 okay、`mmc@fe2d0000`(SDIO)
不得 okay、GPU compatible 不得含 CSF 串。负例自测逐条精确报红。

要确认某个已刷镜像实际加载的是哪份 DTB，一条命令：

```bash
cat /proc/device-tree/model
# "DCZTL DC A588" ⇒ 本板件；"EasePi R2" ⇒ 该镜像套的是 R2 件（与本板硬件不符）
```

框架层面仍按官方 R2 的做法对齐（`BOOTCONFIG`/`KERNEL_TARGET`/`BOOT_SCENARIO`/
`IMAGE_PARTITION_TABLE`/udev 改名/`eth_order`/`apt-mark hold linux-dtb`），这些已在
`config/boards/dc-a588.csc` 里逐条注明「官方 easepi-r2 同款」。

### 10.10 两处**有意偏离原厂**（2026-11-30 实机事故倒逼；勿回退）

事故现象（HDMI 屏幕取证）：刷入 r27 后停在 `(initramfs)` 急救 shell ——
`ALERT! PARTUUID=614e0000-0000 does not exist. Dropping to a shell!`。两个网口零流量、
后台 `192.168.100.1` 打不开，都是"根没挂上、systemd 从未启动"的下游表现。

| 项 | 原厂（定昌 BSP） | 本仓 | 依据 |
|---|---|---|---|
| `/chosen/bootargs` | `earlycon=… console=ttyFIQ0 … root=PARTUUID=614e0000-0000 rw rootwait` | **删除**，改 `stdout-path = "/serial@feb50000:1500000n8"` | `root=PARTUUID=614e0000-0000` 是 RK Android SDK 占位值：Android gpt 里 rootfs 是这个分区 UUID，本镜像却是 MBR + `rootdev=UUID=<每次构建都变>`。U-Boot 的 fdt fixup **只在 `/chosen` 无 bootargs 时**才写环境变量值，因此这行会**永久盖掉** boot.scr 的 `root=`，任何一次构建都必然挂根失败。主线 rk3588-evb 等全部只在 `/chosen` 留 `stdout-path`。 |
| `/fiq-debugger` | `status = "okay"` | `status = "disabled"` | 内核 `CONFIG_FIQ_DEBUGGER=y`（已从镜像内 `config-6.1.115-vendor-rk35xx` 核实）。该节点使能时独占 `rockchip,serial-id = <2>` 并注册成 `ttyFIQ0`，`ttyS2` 不出现 ⇒ `console=ttyS2,1500000` 静默失效 ⇒ 内核接手后串口零输出（正是本次排查长期"看不见"的原因）。本仓 console 走框架 ttyS2（`&uart2` 已单独 okay 并保留原厂 `uart2m0` 引脚组）；不引导 Android，原厂 FIQ 通道无用。 |

**坑（2026-11-30 run #34 踩到）**：`bootargs` 不只写在板级 dts 里 —— 本文件顶部 include 的
内核公共头 `rk3588-linux.dtsi` 同样带一份，而且更长（尾部多 `rcupdate.rcu_expedited=1
rcu_nocbs=all`）。只把自己那份删掉，**继承来的一样会留着**，产物 DTB 里仍然是
`root=PARTUUID=614e0000-0000`（run #34 的产物就是被门禁这么拦下的）。必须写成：

```dts
chosen {
	/delete-property/ bootargs;
	stdout-path = "/serial@feb50000:1500000n8";
};
```

写 `bootargs = "";` 没用 —— 那是一个空值的 bootargs 属性，照样会把引导器的 `root=` 盖掉。

两处差异已在 `tools/factory-parity-audit.py` 的 `WHITELIST` / `PROP_WHITELIST` 逐条登记理由
（原厂审计仍是"硬红 0"），并由 CI 新增门禁 `控制台/挂根门禁` 机器守住：
`/chosen` 不得有 `bootargs`、`stdout-path` 必须在位、`fiq-debugger` 必须 `disabled`。三条任一
不满足直接拒绝出包。

**现场复核**（改坏了会立刻看见）：进系统后

```bash
cat /proc/cmdline      # root= 必须是 UUID=<根分区>，不能是 PARTUUID=614e0000-0000
dmesg | grep -i "ttyS2\|fiq"   # 应见 ttyS2 注册，且无 ttyFIQ0 抢占
```

> 串口调试提示：`armbianEnv.txt` 里 `verbosity=1` ⇒ bootargs 的 `loglevel=1`，只放行
> `KERN_EMERG`，正常启动的 INFO 日志会被压掉。想在串口上看完整内核日志，把 SD 卡
> FAT 分区上的 `armbianEnv.txt` 改成 `verbosity=7`（Windows 直接可编辑，免重刷）。

