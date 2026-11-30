# 基线件来源档案（SOURCE）

本文件记录 `factory/` 三个文件的确切来处。**换件必须改这里**，否则下一轮审计就没有可比对的锚点。

## 零、采用决策（2026-11-30 定案）

业主于 2026-11-30 明确指定：**以 `yifengyou/dc-a588-kernel-6.1.115` 的板级 DTS 为基线，
认定其为出厂 DTS**。本目录自此是该口径下的唯一对照件，不再并行维护第二套基线，
也不再因为「另一个仓库写法不同」而反复翻案。

这是**采用决策**，不是证据升级 —— 第四节的边界（本件系 BSP 源码件、非固件提取）
依旧成立，只是「拿哪份当锚点」已经拍板。将来若真的从原厂固件里取到 DTB，
用第六节的命令复核一次即可：无差异则边界自动消解；有差异则按第六节的顺序改
（先 `factory/`，再 `patch/`），**不要反过来**。

## 一、取件坐标

| 项 | 值 |
|---|---|
| 仓库 | `github.com/yifengyou/dc-a588-kernel-6.1.115` |
| 分支 | `master` |
| Commit | `6990a20860ca028490e7563eb17ac30c83518b98` |
| 提交日期 | 2025-07-08 |
| 提交说明（原文） | `add dc-a588 dts suport. dts from qq group.` |
| 取件路径 | `arch/arm64/boot/dts/rockchip/rk3588-dc-a588.dts`<br>`arch/arm64/boot/dts/rockchip/rk3588-dc-a588.dtsi` |
| 取件方式 | GitHub raw 直取（HTTPS），**不是**固件解包 |
| 取件时间 | 2026-11-29 |

## 二、文件清单

| 文件 | 字节 | 行 | DTB 节点 | SHA-256 |
|---|---|---|---|---|
| `rk3588-dc-a588.dts` | 20,554 | 887 | — | `4b6fcd9f5e3e15511876e83cebab8e8dc3239d42ef92f8b263660171b1e20ae1` |
| `rk3588-dc-a588.dtsi` | 9,028 | 538 | — | `ff68833e46f448fb6a3e02340538e29134ac11fa797a7a99b07e7153907ddb3d` |
| `rk3588-dc-a588.dtb` | 276,752 | — | 1,536 | `ccbac72d33f6c07377698469b04272e44a8c27b24f397c1fc0d9dd5db3836004` |
| `DC-A588-V04-spec.pdf` | 4,913,556 | 22 页 | — | `ce6370452166f500504fa9697c4ed6927fb6d300a6ba20f7191274fdbe78def9` |

`.dtb` 是本仓用 `kern-mini` 骨架重编的产物（命令见第五节），不是上家提供的二进制。
保留它是为了让审计有一个**与源码严格对应**的对照件。

`DC-A588-V04-spec.pdf` 是**定昌官方产品规格书 V04**（`DC-A588-V04`，V1.0 / 2024-05-24，
22 页），取自 `dcsmt.cn/h-pd-24.html` → 资料下载 → 规格书，实际文件直链在定昌 WIKI：
`http://wikicn.gzdcsmt.com/uploads/book/20261105/fcdeca9de90dc862b7892ab478a8f7fb.pdf`
（2026-11-05 上传版）。它不是原理图，但**第六章「接口定义」有 26 个接口的逐脚定义表**
（6.1.1~6.1.26 + 6.2 USB 口对外供电说明），连接器侧的引脚信息比原理图更直接可用。
`tools/spec-pins-crosscheck.py` 把这张表固化成数据，直接对 DTB 求值。

## 三、为什么换成这份

上一版基线取自 `linyueweia/DC-A588` 的 `armbian-conf/dc-a588-bsp-dts/`。那是一份**孤立的 DTS 片段目录**：没有内核树上下文，谁都能往里丢文件，无法区分哪段是原厂、哪段是适配者为跑 Armbian 加的。

本版来自一棵**完整内核源码树**，特征是成体系的：

- 根目录有定昌 BSP 的构建件：`dc-a588.sh`（板级构建脚本）、`boot.its`（FIT 镜像描述）、`logo.bmp` / `logo_kernel.bmp`（开机 logo）
- 板级文件放在 `arch/arm64/boot/dts/rockchip/`，与 RK 官方 BSP 布局一致
- 同一份 DTS 在作者的 5.10 与 6.1 两棵内核树里**逐字节相同**（两棵树独立提交、大小同为 20,554 B，`cmp` 无差异）
- 全文 887 行里**没有**上一版存在的 `fusb302` / `vbus5v0_typec` / `usbc0` / `sdio_pwrseq` 等第三方 bring-up 段落

这些特征指向「定昌随板发给客户的 BSP 源码包」，而不是某人为适配 Armbian 而改出来的工作副本。**这是本版比上一版可信的全部理由，也是它的上限。**

## 四、证据边界（这一节不许删）

> **这份文件仍然不是从原厂固件镜像里提取的。**
>
> 提交说明自述 `dts from qq group` —— 经手人是从技术群里拿到的，不是自己从机器里 dump 的。
> 它能证明的是「这是定昌 BSP 交付物的形态」，**不能**证明「与你手上那台机器的 flash 里跑的 DTB 逐字节相同」。

差别是真实存在的：厂商发布固件时完全可能另改一份（改 `model`、关某个功能、动分区表），
而源码树里留的是"设计版"。所以拿到原厂 Ubuntu / Android / DB12 固件后，必须用
`tools/reverify-factory.py` 拿真 DTB 复核一次，见第六节。

## 五、复现编译

```bash
# 依赖：kern-mini 骨架（含 rk3588.dtsi / rk3588s.dtsi / rk3588-rk806-single.dtsi /
#       rk3588-linux.dtsi / rk3588s-pinctrl.dtsi / include/dt-bindings）
cd kern-mini
cp factory/rk3588-dc-a588.dts* arch/arm64/boot/dts/rockchip/
cpp -nostdinc -I include -I arch/arm64/boot/dts/rockchip \
    -undef -D__DTS__ -x assembler-with-cpp \
    -o /tmp/pre.dts arch/arm64/boot/dts/rockchip/rk3588-dc-a588.dts
dtc -@ -I dts -O dtb -o /tmp/factory.dtb /tmp/pre.dts
sha256sum /tmp/factory.dtb     # 应得 ccbac72d...6004
```

`-@` 不能省：vendor 树的 pinctrl 用了 `/omit-if-no-ref/`，不加 `-@` 会丢掉
348 个未被引用的 pinctrl 组（1,539 → 1,143 节点），后续全树比对会产生 350 条假红。

## 六、复核通道

```bash
# 拿到原厂固件里的 DTB 后，一条命令判断哪些结论要翻案
python3 tools/reverify-factory.py /path/to/原厂.dtb

# 直接对比两棵 DTB 的全树语义差异（硬红必须为 0）
python3 tools/factory-parity-audit.py --baseline factory/rk3588-dc-a588.dtb \
        --candidate build/rk3588-dc-a588.dtb
```

真件与本件一致（差异 0）⇒ 本目录可升格为「已证实的出厂真值」，届时删掉第四节。
不一致 ⇒ 按输出逐项判读，先改 `factory/`，再改 `patch/`，**不要反过来**。

## 七、原理图为什么拿不到（2026-11-30 查证结论）

定昌把「电路原理图、PCB CAD 图纸」写成对外卖点（见 `gzdcsmt.com/sys-nd/1161.html`），
但**公开下载区没有**。三处官方渠道逐一查过：

| 渠道 | 结果 |
|---|---|
| `dcsmt.cn/h-pd-24.html` 资料下载（13 项） | 规格书 / 结构图 / 固件 / 屏参 / 平台工具 / 认证资料 / API / 视频教程 / 烧写流程 / 串口说明 / 双屏异显 / 双屏双触 / 固件修改工具 —— **无原理图、PCB、CAD** |
| `dcztl.com/sys-pd/173.html`（智通利，同公司） | 同上 13 项，同样无原理图 |
| `wikicn.gzdcsmt.com` 文档中心 | 各板卡页只挂「产品规格书」 PDF，无硬件图纸 |

原理图属 NDA 资料，需联系商务单独索取，公开渠道拿不到。

**替代方案（已落地）**：官方规格书 V04 第六章的逐脚定义表，覆盖全部对外连接器。
它能回答「某根脚在连接器上是什么信号」，这正是核对 USB 分座、GPIO 排针、触摸口所需要的；
原理图多出来的只有内部网络连接（如 HUB 芯片型号、屏供电跳线拓扑），对 DTS 无直接影响。

配套工具：`python3 tools/spec-pins-crosscheck.py build/board.dtb`

它不依赖 `factory/` 基线，直接拿规格书引脚表对 DTB 求值，因此能独立发现
「基线本身就错」这类问题 —— 例如 `GPIO3_A0` 被 `sdiom1_pins`（WiFi SDIO）占用，
而规格书把它列为 GPIO 排针 IO1。这种冲突在「本仓 vs 基线」的比对里永远看不到。

## 八、官方固件真件（2026-11-30；第四节的证据边界就此关闭）

业主解析 5 个官方整机固件得 637 对 dtb/dts（`github.com/linyueweia/GG-DTB`），
A588 相关真件入库 `official-fw/`。其中 `05_fnOS_dc-a588.dtb` 与本仓基线**同名
同 model 同源码**（fnOS 2026-09 整机镜像 BOOT 分区），全树审计 96% 一致，
差异三类（fnOS 删 4G/SD 供电轨、关 rng/dmc/dfi、公共树演进）见 README §10.9。

**第四节"它是设计版真值、不是 flash 里那一份"的上限就此解除**：
官方运行时真件证实了基线的全部关键外设判据。第四节保留原文以存照，
但按本节结论执行。
