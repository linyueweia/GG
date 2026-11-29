# factory —— 出厂设备树参考基线（**来源未证实，待原厂固件复核**）

来源：`github.com/linyueweia/DC-A588` → `armbian-conf/dc-a588-bsp-dts/`
（目录名自称 "bsp-dts"，板型 `model = "DCZTL DC A588"`）。

> ⚠️ **重要：本目录不是从定昌原厂固件里提取的。**
>
> 它是第三方仓库中的一份存档件。我们**没有**来自原厂 Android 12 / Ubuntu / DB12
> 固件镜像的 DTB，因此无法证明这三件套与出厂形态逐字节相同。
> 当前的定位是：**在所有可获得的材料里，与 DM 系列硬件最贴近的一份参考**，
> 不是"权威真值"。拿到原厂固件 dump 之后必须复核，复核方法见文末第五节。

| 文件 | 大小 | SHA-256 |
|---|---|---|
| `rk3588-dc-a588.dts` | 22,303 B / 997 行 | `ccfdd09f7f1dd3b7d2c5fb7e5d70c602f908c7555f174395c84df39cf9bed7d2` |
| `rk3588-dc-a588.dtsi` | 8,523 B / 521 行 | `b7fca008c970ea1484e354e2b09b5e70f96519c442ea96469ded9ee66dc05103` |
| `rk3588-dc-a588.dtb` | 275,002 B / 1,536 节点 | `c9e09906e3ddf9338df840d45211a1314838f5b7fad5e243558029f04b0ce89f` |

## 一、"同源自证"只证明了一件事

三件套放进 vendor 6.1 上游树重编：
`cpp -nostdinc -I include -I arch/arm64/boot/dts/rockchip -undef -D__DTS__ -x assembler-with-cpp`
→ `dtc -@ -I dts -O dtb` → 275,106 B / 1,537 节点，与交付 `.dtb` 全树语义审计
**属性差异 0**（多出的 1 个节点是 `-@` 生成的 `__symbols__`）。

**这证明的是 `.dts` 与 `.dtb` 是同一份东西（互为源码与产物），不证明它们的来源是原厂。**
两份文件可以一起错。这一点不能混淆。

## 二、置信度分级（哪些结论根本不靠这份文件）

| 结论 | 独立证据 | 依赖本目录 | 风险等级 |
|---|---|---|---|
| 风扇接口**只有电源、无 GPIO 控制** | 规格书 V04 PDF 接口定义只有 VCC/GND 脚 | 否 | 低 |
| 板载 WiFi 走 **SDIO** 而非 PCIe | 三个 PCIe 控制器已被 mini-PCIe 座 / RTL8111 / `#if 0` 占满，无第三条通道 | 否 | 低 |
| 网口 **RGMII 引脚映射** | 与本件、EVB7 三方一致；且 EEE 修复已在实机网络栈验证 | 否 | 低 |
| SYS LED = **GPIO4_B0 / ACTIVE_LOW / timer** | 无 | **完全是** | **中** |
| 电源轨 `vcc5v0-host` / `vcc-3v8-4g` / `vcc3v3-pcie` / `vcc-3v3-sd-s0` **不存在** | 无 | **完全是** | **中** |
| `vepu` / `rng` 保持 `disabled` | 无 | **完全是** | 低（使能与否只影响功能可用性） |
| `aliases` mmc 序号 0/1/2 | 无 | **完全是** | 低（有 udev/by-path 兜底） |

**为什么 LED 与电源轨两项绑在一起**：本件里 `GPIO4_B0` 被用作 `/leds/work`，同时
**没有** `vcc5v0-host` 节点；而 EVB7 公版里同一脚是 `vcc5v0-host` 的 USB 5V 使能。
两者互斥、但本件内部自洽 —— 这至少说明写这份 DTS 的人是在这块板子上真做过事的，
不是照抄公版。**这仍是旁证，不是原厂证明。**

**最坏后果评估**：即使本件整个是错的，后果是「LED 不亮 / 某个 5V 轨不上电 /
编码器不可用」这类功能缺失，**不会损坏硬件**；而按 EVB7 补上那 5 条 regulator 的
后果是同一 GPIO 被两个消费者争用（LED 以 timer 翻转 USB 供电），是更差的一侧。
所以当前取的是**风险更低的一侧**，不是"证据更足的一侧"。

## 三、使用规则

1. CI 与本地审计一律用本目录的 `.dtb` 作为对照件，不用
   `../docs-ref/extracted.dts`（那是 EVB7 公版，`model = "Firefly roc-rk3399-pc PLUS"`，
   见 `../README.md` 第十节）。
2. **本目录只读**：任何"与参考件不一致"的改动都发生在
   `../patch/kernel/rk35xx-vendor-6.1/dt/`，不在这里改。
3. 换件 = 换基线，必须同步更新本文件 SHA-256、在提交信息里写清来由，
   并重跑 `factory-parity-audit.py` + `pin-map-audit.py` + `board-parity-check.py`。

## 四、拿到原厂固件后，怎么提取 DTB

不用解包工具，直接在镜像里按 FDT 魔数 `0xD00DFEED` 扫：

```bash
python3 extract-dtb.py 原厂固件.img --list        # 先看有几份
python3 extract-dtb.py 原厂固件.img -o out --grep a588
```

`extract-dtb.py` 支持 `update.img`(RKAF) / Android `boot.img` / rootfs 镜像 /
整卡镜像，也能解 gzip 内嵌的 `.dtb.gz`。板子能启动时更快：

```bash
cat /sys/firmware/fdt > /tmp/factory.dtb        # Linux 侧运行中的那一份
```

## 五、复核：一条命令判断哪些结论要翻案

```bash
python3 ../tools/reverify-factory.py /path/to/原厂.dtb
```

输出会给出：新件 `model` 与节点数、与本仓 DTB 的硬红/仅出厂/仅本仓、
与**当前基线**在关键节点上的逐项差异（LED / 电源轨 / vepu·rng / pinctrl），
以及「哪几条判据需要改、改成什么」。差值为 0 则本目录可升格为已证实的出厂真值。
