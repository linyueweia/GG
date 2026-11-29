# factory —— 出厂设备树参考基线

**来源**：`yifengyou/dc-a588-kernel-6.1.115` @ `6990a20`（`arch/arm64/boot/dts/rockchip/`）
完整坐标、提交说明、SHA-256、复现命令见 [`SOURCE.md`](SOURCE.md)。

**一句话定位**：这是目前能拿到的、最接近定昌出厂形态的板级 DTS —— 它来自一棵完整的定昌 BSP 内核树，
而不是某人为跑 Armbian 改出来的片段。但它**依然不是从固件镜像里提取的**（作者自述 "dts from qq group"），
所以它是"设计版真值"，不是"flash 里那一份"。

## 一、文件

| 文件 | 字节 / 行 | 说明 |
|---|---|---|
| `rk3588-dc-a588.dts` | 20,554 / 887 | 板级主文件，`model = "DCZTL DC A588"` |
| `rk3588-dc-a588.dtsi` | 9,028 / 538 | 板级公共段（电源轨、pinctrl、USB、SD） |
| `rk3588-dc-a588.dtb` | 276,752 / 1,536 节点 | 由上面两份重编（`dtc -@`），供审计对照 |
| `SHA256SUMS` | — | 三件的校验和，`sha256sum -c` 可直接验 |

## 二、与上一版基线的差异（结论翻案表）

上一版取自 `linyueweia/DC-A588` 的 `armbian-conf/dc-a588-bsp-dts/`。两版在关键节点上**不一致**，
以本版为准的理由见 `SOURCE.md` 第三节。逐项：

| 项 | 上一版（已弃用） | **本版（当前基线）** | 影响 |
|---|---|---|---|
| SYS LED | `&gpio4 RK_PB0` / `timer` / ACTIVE_LOW | **`&gpio3 RK_PB7` / `heartbeat`** / ACTIVE_HIGH（在 dtsi 的 `leds` 节点） | GPIO4_B0 在本版是 `vcc5v0-host` 使能脚，同脚复用会让 USB 5V 随 LED 翻转 |
| `vcc-3v8-4g`（4G 模组 3.8V） | 节点不存在 | **存在**（GPIO3_B4 使能，boot-on + always-on） | 不建＝mini-PCIe 位 4G 模组不上电 |
| `vcc5v0-host`（USB 5V） | 节点不存在 | **存在**（GPIO4_B0 使能） | 不建＝4 个 USB Host 口无 5V |
| Type-C `fusb302@22`（第三方版） | 第三方适配版有（i2c6，含 usb-c-connector、DP altmode） | **没有**——原厂整棵树无此芯片，且**板上并没有 Type-C 口**（官网参数只有 USB OTG 调试口） | 保留＝i2c6 上 probe 一个不存在的器件，超时并拖慢启动 |
| `usbdrd_dwc3_0` | `dr_mode = "otg"` + role-switch | **`dr_mode = "host"` + `extcon = <&u2phy0>`** | OTG 口原厂按 host 用，靠 u2phy 做角色检测 |
| `hdptxphy_hdmi0/1` | 写作 `&hdptxphy0/1`（PCIe/SATA 模式） | **`&hdptxphy_hdmi0/1` 均 okay**（HDMI 模式） | PHY 归 HDMI；SATA0 走 `combphy0_ps`，两者不冲突 |
| `rng`（TRNG） | 删除 | **okay** | 原厂使能，删除会让 `hw_random` 退化到软件熵池 |
| `vepu` | disabled | disabled | 两边一致（编码走 `rkvenc0/1`） |
| `aliases` mmc | dts 里显式写 0/1/2 | dts 里只写 0/1，**mmc2 由内核树 `rk3588-linux.dtsi` 提供** —— 两版编译产物都是 mmc0/1/2，无实际差异 | 无 |

## 三、本仓相对本基线的增强（只有 3 处）

全部集中在 `../patch/kernel/rk35xx-vendor-6.1/dt/rk3588-dc-a588.dts` 文件末尾的
「本仓增强段」，每条都写了 *原厂状态 / 补的依据 / 失效后果*：

1. `&uart2` okay（引脚组保持原厂 `uart2m0`）—— 框架 serial console 需要
2. `&sdio` + `sdio-pwrseq` —— 板载 WiFi，原厂 `disabled` 且无该节点
3. `&rgmii_phy { eee-broken-1000t; }` —— RTL8211F + stmmac 的静默丢包

**除此之外，本仓 DTS 与本目录的 `.dts` / `.dtsi` 逐字节相同。** 这不是"差不多"，是 `cmp` 无差异。

## 四、使用规则

1. 审计一律用本目录 `.dtb` 作对照件，不用 `../docs-ref/extracted.dts`
   （那是 EVB7 公版，`model = "Firefly roc-rk3399-pc PLUS"`，节点路径可参考，配置不可参考）。
2. **本目录只读**。任何"与基线不一致"的改动都发生在 `../patch/.../dt/`，不在这里改。
3. 换件 = 换基线，必须同时：改 `SOURCE.md` 坐标 → 重算 `SHA256SUMS` → 更新本文件第二节翻案表
   → 重跑 `factory-parity-audit.py` / `pin-map-audit.py` / `board-parity-check.py`。
4. 基线错时的修法：**先改 `factory/`，再改 `patch/`**，禁止拿 `patch/` 去迁就错基线。

## 五、拿到原厂固件后怎么复核

```bash
cat /sys/firmware/fdt > /tmp/factory.dtb       # 板子能启动时最快
python3 ../tools/reverify-factory.py /tmp/factory.dtb
```

输出给出：真件的 `model` / 节点数 / 指纹，与本仓 DTB 的硬红·仅出厂·仅本仓，
以及与**当前基线**在 LED、电源轨、`vepu`/`rng`、mmc 序号上的逐项对照。
差异为 0 ⇒ 删掉本文件开头那句"不是从固件提取"，本目录升格为已证实真值。
