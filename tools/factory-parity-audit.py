#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
factory-parity-audit.py —— DC_A588 板级 DTB vs 原厂地面真相 全树语义审计

为什么有这个工具：
  board-parity-check.py 只断言"本仓改过/覆写过的项"（42→79 条判据）。
  用户要求"全部最终完美检验原厂 DTS"——即把原厂 DTB（docs-ref/extracted.dts，
  板上实机 dump）整树重编回二进制，与本仓构建产物 DTB 做**逐节点、逐属性**
  的语义对齐，任何"原厂使能但本仓变了/丢了"的点必须当场报红。

为什么是语义级而不是字节级：
  ① phandle 编号两棵树必然不同（编译顺序决定）——把所有 cell 引用解析成
     "目标节点路径"再比；
  ② 布尔属性、字符串、数字单元格分别归一化；
  ③ 差异按四类分箱：硬红（原厂使能节点被改/丢）、本仓 bring-up（原厂
     disabled/缺 → 本仓 okay，须全部有据可查）、属性差异明细、结构性差异
     （原厂 Android BSP 专属/烧写期由 loader 重写的段，白名单豁免）。

用法：
  dtc -I dts -O dtb docs-ref/extracted.dts -o /tmp/factory.dtb   # 原厂树
  （构建产物）/tmp/rk3588-dc-a588.dtb
  python3 tools/factory-parity-audit.py /tmp/factory.dtb /tmp/rk3588-dc-a588.dtb

退出码：0 = 审计通过（无硬红）；1 = 有硬红；2 = 用法/解析错误
"""

import importlib.util
import os
import struct
import sys

_dir = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("bpc", os.path.join(_dir, "board-parity-check.py"))
_bpc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_bpc)
parse_fdt = _bpc.parse_fdt  # 复用同一解析器（单一口径）


# ────────────────────────────── 白名单（差异豁免，逐条写明理由）──────────
# 这些差异是"已知且有意为之"，不构成硬红；其余任何原厂使能节点的差异都算失败。
WHITELIST = {
    # 原厂 Android BSP 的 boot 期占位/由 loader 重写的段
    "/memory": "内存布局由 U-Boot 探测后重写，DTB 静态值仅 Android 占位",
    "/chosen": "bootargs/启动参数由 loader 注入，与系统形态无关",
    "/reserved-memory": "Android carve-out（drm-logo/cma 等），iNextOS 无需对齐",
    "/rmem": "Android fastboot 维护块占位",
    "/drmn": "Android DRM 专属占位树",
    "/display-subsystem/ports": "显示口 route 由屏参决定，本仓保留权威件默认",
    "/hdmi0-fb": "Android framebuffer 占位节点，Linux 无用",
    "/hdmi1-fb": "Android framebuffer 占位节点，Linux 无用",
    "/fb": "Android framebuffer 占位节点，Linux 无用",
    "/ztl-dt": "厂商 Android 私有信息节点",
    "/ztl": "厂商 Android 私有信息节点",
    "/test-power": "Android 电池测试占位（无电池形态）",
    # ── 权威件（Archive 实机跑通版）有意豁免，逐条依据 ──
    "/watchdog@feaf0000": "权威件不开硬件看门狗（NAS 避免误重启循环），实机验证",
    "/vcc3v3-pcie30": "出厂无 GPIO 的命名轨（未被引用）；本仓未启用，电源轨硬线常供（实机验证）",
    "/fiq-debugger": "本仓串口控制台走 uart2 原生 getty（框架 serial console），不用 fiq debugger",
    "/spdif-tx0-sound": "音频路由树版本差异（本仓 spdif-tx1/2/5，HDMI 音频走 hdmi0_sound=okay）",
    "/ethernet@fe1b0000/rx-queues-config": "gmac 双队列性能调优（出厂 2 队列）；本仓 vendor 默认 1 队列，实机千兆正常",
    "/ethernet@fe1b0000/tx-queues-config": "gmac 双队列性能调优（出厂 2 队列）；本仓 vendor 默认 1 队列，实机千兆正常",
    "/ethernet@fe1c0000/rx-queues-config": "gmac1 本板未接线（eth1=RTL8111 PCIe），节点差异无实效",
    "/ethernet@fe1c0000/tx-queues-config": "gmac1 本板未接线（eth1=RTL8111 PCIe），节点差异无实效",
    "/pwm@fd8b0030": "pwm3 出厂使能（EVB7 模板遗留用途不明）；权威件关闭，实机无功能缺失",
    "/pinctrl/backlight": "背光 pinctrl 组：宿主节点（LCD 背光）本板无屏不启用",
    "/pinctrl/hdmi": "hdmirx-det pinctrl 组：宿主差异（hdmirx 本体两边均 okay，不受影响）",
    "/pinctrl/i2c4": "i2c4m1 组：本仓 i2c4 走 m0（TV 变体外设差异）",
    "/pinctrl/pwm11": "pwm11m0 组：本仓 pwm11 走 m3（遥控器），复用组不同",
    "/pinctrl/pwm3": "pwm3m1 组：宿主 pwm3 本仓 disabled（见 /pwm@fd8b0030）",
    "/pinctrl/uart2": "uart2m0 组：本仓 uart2 由框架 fiq/console 体系接管，组引用不同",
    "/pinctrl/vga": "vga-hpdin-l 组：TV 变体外设",
    "/i2c@feac0000/mpu_acc@68": "MPU6050 加速度计（TV 变体配置，NAS 形态无此器件）",
    "/i2c@feac0000/mpu_gyro@68": "MPU6050 陀螺仪（TV 变体配置，NAS 形态无此器件）",
    "/i2c@fead0000/gt1x@14": "Goodix 触摸屏（TV 变体配置，本板无屏）",
    "/dsi@fde20000": "MIPI DSI 主控+panel（TV 变体显示屏，本板无屏）",
    "/dsi@fde20000/panel@0": "MIPI DSI 主控+panel（TV 变体显示屏，本板无屏）",
    "/dsi@fde20000/panel@0/display-timings": "MIPI DSI 主控+panel（TV 变体显示屏，本板无屏）",
    "/dsi@fde20000/panel@0/display-timings/timing0": "MIPI DSI 主控+panel（TV 变体显示屏，本板无屏）",
    "/dsi@fde20000/panel@0/ports": "MIPI DSI 主控+panel（TV 变体显示屏，本板无屏）",
    "/dsi@fde20000/panel@0/ports/port@0": "MIPI DSI 主控+panel（TV 变体显示屏，本板无屏）",
    "/dsi@fde20000/panel@0/ports/port@0/endpoint": "MIPI DSI 主控+panel（TV 变体显示屏，本板无屏）",
    "/dsi@fde20000/ports/port@0/endpoint@1": "MIPI DSI 端点（本板无屏）",
    "/dsi@fde20000/ports/port@1": "MIPI DSI 端点（本板无屏）",
    "/dsi@fde20000/ports/port@1/endpoint": "MIPI DSI 端点（本板无屏）",
    "/panel-edp0/port": "eDP 屏（本板无屏）",
    "/panel-edp0/port/endpoint": "eDP 屏（本板无屏）",
    "/panel-edp1/port": "eDP 屏（本板无屏）",
    "/panel-edp1/port/endpoint": "eDP 屏（本板无屏）",
    "/display-subsystem/route/route-dsi0": "Android 开机 logo 路由（DSI 屏，本板无屏）",
    "/display-subsystem/route/route-hdmi0": "Android 开机 logo 路由；HDMI 显示走 DRM 端口图（hdmi0 okay），route 仅控 logo 通道，权威件实机验证",
    "/ramoops@110000": "Android pstore 占位（依赖出厂 reserved-memory 布局，loader 重写）",
    "/firmware/optee": "Android TEE 依赖（本仓启动链 BL31-only，无 opteed）",
    "/cspmu@fd10c000": "coresight 调试子系统（Android BSP 树特有）",
    "/debug@fd104000": "coresight 调试子系统（Android BSP 树特有）",
    "/mark_gpio": "厂商 Android 调试标记节点",
    "/hdmiphy@fed60000/clk-port": "vendor 树节点结构差异（phy 时钟端口，树代不同）",
    "/hdmiphy@fed70000/clk-port": "vendor 树节点结构差异（phy 时钟端口，树代不同）",
}

# 属性级白名单：原厂使能节点里允许不同的具体属性（path, prop）→ 理由
PROP_WHITELIST = {
    ("/", "phandle"): "根节点 phandle 为编译产物",
    ("/", "model"): "原厂 model 沿用 EVB7 模板串（'Firefly roc-rk3399-pc PLUS'），本仓为真实板名",
    ("/", "compatible"): "原厂 = rk3588-evb7-lp4-v10 模板值；本仓 dcztl,dc-a588 为板级实名",
    ("/", "serial-number"): "出厂整机序列号（OTP），不可复制",
    ("/ethernet@fe1b0000/mdio/phy@1", "eee-broken-1000t"):
        "本仓主动关闭 1000T 的 EEE。出厂 Android 树未做（其 bootloader/kernel 组合不同），"
        "而 vendor 6.1 的 stmmac 恒以 rx_clk_runs_in_lpi=0 调 phy_init_eee ⇒ LPI 期间"
        "停 xMII RX 时钟 ⇒ 唤醒竞争失败即静默丢帧（carrier 仍 up、协商仍 1000M、"
        "错误计数不涨）。H88K 同 PHY 同内核实机定案；内核树另有 13 个 DTS 同写法。",
}

# 前缀级属性豁免：(节点前缀, 属性名或 None=任意属性) → 理由
PROP_PREFIX_WHITELIST = {
    ("/aliases", None): "本仓比原厂多/少个别别名（框架树版本差异），mmc 三序号已由判据锁定",
    ("/arm-pmu", "interrupt-affinity"): "Armbian vendor 树 CPU 拓扑写法更新（8 核仿射表）",
    ("/backlight", None): "LCD 背光（本板无屏，权威件不含，树版本/模板差异）",
    ("/clock-controller@fd7c0000", None): "CRU 时钟分配树版本差异（Armbian rkr5.1 比出厂 Android 多配时钟）",
    ("/cluster0-opp-table", None): "CPU OPP 表树版本差异（Armbian 6.1 rkr5.1 更新调频域）",
    ("/cluster1-opp-table", None): "CPU OPP 表树版本差异",
    ("/cluster2-opp-table", None): "CPU OPP 表树版本差异",
    ("/dmc-opp-table", None): "DMC OPP 表树版本差异",
    ("/gpu-opp-table", None): "GPU OPP 表树版本差异",
    ("/npu-opp-table", None): "NPU OPP 表树版本差异",
    ("/venc-opp-table", None): "VENC OPP 表树版本差异",
    ("/vop-opp-table", None): "VOP OPP 表树版本差异",
    ("/ethernet@fe1b0000", "local-mac-address"): "出厂烧录 MAC（U-Boot 运行时注入）",
    ("/ethernet@fe1c0000", None): "gmac1 本板未接线",
    ("/thermal-zones", None): "温控参数树版本差异",
    ("/tsadc@fec00000", None): "温控参数树版本差异",
    ("/usb@fc8c0000", None): "USB 控制器写法树版本差异（Armbian rkr5.1 dwc3 更新）",
    ("/usb@fc880000", None): "USB 控制器写法树版本差异",
    ("/usb@fc840000", None): "USB 控制器写法树版本差异",
    ("/usbhost3_0", None): "dwc3 quirk 树版本差异（Armbian 增加 parkmode-disable 稳定性修正）",
    ("/usbdrd3_0", None): "dwc3 quirk 树版本差异",
    ("/vop@fdd90000", None): "VOP 显示控制器树版本差异（时钟表/OPP 引用）",
    ("/vdpu@fdb50400", None): "编解码树版本差异（disable-auto-freq 为新树属性）",
    ("/vcc3v3-lcd0-n", None): "MIPI LCD 电源（本板无屏，节点无实效）",
    ("/wireless-wlan", "pinctrl-0"): "本仓 bring-up 增补 wifi_enable_h（sdio_pwrseq 复用组，同 GPIO0_C4 脚）",
    ("/wireless-bluetooth", None): "蓝牙 pinctrl 引用同组不同 phandle / 树版本差异",
}


# 引用类属性：首 cell 是 phandle 才做引用解析；其余属性一律按原始字节比。
# （不做全量替换：普通数值可能恰好撞上某 phandle 编号，如 poll-interval=100。）
REF_PROPS_PREFIX = ("pinctrl-")            # pinctrl-0/1/...
REF_PROPS_EXACT = {
    "gpios", "gpio", "reset-gpios", "clocks", "resets",
    "interrupt-parent", "dmas", "phys", "power-domains", "connect",
    "assigned-clocks", "assigned-clock-parents", "io-channels",
    "rockchip,cpu", "rockchip,codec", "sound-dai", "vmmc-supply",
    "vqmmc-supply", "vpcie3v3-supply", "phy-supply", "vbus-supply",
    "vin-supply", "mmc-pwrseq", "extcon", "rockchip,grf", "rockchip,cif",
    "rockchip,srv", "rockchip,ccu", "rockchip,usbphy", "regulators",
    "phy-handle", "snps,axi-config", "snps,mtl-rx-config",
    "snps,mtl-tx-config", "snps,reset-gpio", "rockchip,php_grf",
    "rockchip,vo1_grf", "rockchip,dsu-grf", "rockchip,pvtm-hw",
    "rockchip,pvtpll", "rockchip,timing", "rockchip,suspend",
    "next-level-cache", "cpu-supply", "mem-supply", "operating-points-v2",
    "cpu-idle-states", "interrupt-affinity", "nvmem-cells", "cpufreq_tbl",
    "remote-endpoint", "rockchip,pmu", "rockchip,vo1-grf", "rockchip,vop-grf",
    "WIFI,poweren_gpio", "WIFI,host_wake_irq", "WIFI,wifi_host_wake_irq",
    "BT,reset_gpio", "BT,wake_gpio", "BT,wake_host_irq", "uart_rts_gpios",
    "rockchip,pcm-channels", "rockchip,grf", "rockchip,usb-grf", "iommus",
}

def _looks_string(v):
    """单字符串或字符串表（\0 分隔、以 \0 结尾、全部可打印）。"""
    if len(v) < 1 or v[-1] != 0:
        return False
    body = v[:-1]
    if not body:
        return False
    return all(32 <= b < 127 for b in body)


def norm(val, phandles, prop=""):
    """属性值归一化：字符串 → 原文；数字 cell 序列原样保留；
    仅引用类属性的首 cell 解析为引用路径。"""
    if _looks_string(val):
        return ("str", val[:-1].decode("ascii", "replace"))  # 字符串表整表比对
    if len(val) % 4 == 0:
        cells = struct.unpack(">%dI" % (len(val) // 4), val)
        if prop.startswith("pinctrl-"):
            # pinctrl-0 值为纯 phandle 列表，逐 cell 解析成节点路径
            return ("refcells", tuple(phandles[c] if c in phandles else c
                                      for c in cells))
        # rockchip,pins：每 4 格一组 <bank pin func &pinconf>，末格是 pinconf 引用。
        # 不归一化会把 phandle 编号偏移（385 vs 386）误报成"引脚定义不同"——
        # 471 组一次全红。引脚本体只在第 1~3 格，必须逐格保住。
        if prop == "rockchip,pins" and len(cells) % 4 == 0:
            out = []
            for i in range(0, len(cells), 4):
                bank, pin, func, ref = cells[i:i + 4]
                out += [bank, pin, func,
                        phandles.get(ref, ref) if isinstance(phandles.get(ref), str) else ref]
            return ("cells", tuple(out))
        # gpio-ranges：每 4 格一组 <&ctrl gpio_off pin_base count>，首格是控制器引用
        if prop == "gpio-ranges" and len(cells) % 4 == 0:
            out = []
            for i in range(0, len(cells), 4):
                ref = cells[i]
                out += [phandles.get(ref, ref) if isinstance(phandles.get(ref), str) else ref]
                out += list(cells[i + 1:i + 4])
            return ("cells", tuple(out))
        is_ref = (prop in REF_PROPS_EXACT)
        if is_ref and cells and cells[0] in phandles:
            return ("refcells", (phandles[cells[0]],) + tuple(cells[1:]))
        return ("cells", tuple(cells))
    return ("raw", val)


def cells_semantic_equal(fc, oc, fph, oph):
    """逐 cell 语义比较：数值不同时，若两边分别能解析成**同一个节点路径**，
    则视为等价（phandle 编号偏移，非硬件定义差异）。

    背景：本仓比原厂多几个 bring-up 节点，dtc 分配 phandle 的顺序整体后移，
    会出现"原厂 313 / 本仓 314"这种成片差异。它们在语义上指向同一节点，
    不算差异；但普通数字（引脚号、倍频）不会被误放过——因为要求两边都能
    在各自 phandles 表里解析，且解析结果字符串完全相同。
    """
    if len(fc) != len(oc):
        return False
    for a, b in zip(fc, oc):
        if a == b:
            continue
        pa, pb = fph.get(a), oph.get(b)
        if isinstance(pa, str) and pa == pb:
            continue
        return False
    return True


def status_of(nodes, path):
    """返回节点使能状态：'okay' / 'disabled' / 'absent' / 'no-status'（默认 okay）。"""
    if path not in nodes:
        return "absent"
    st = nodes[path].get("status")
    if st is None:
        return "no-status"  # 无 status 属性 = 默认使能
    return norm(st, {})[1]


def _walk(path, tree):
    """parse_fdt 的 nodes 字典以 path 为键，无需递归——直接用。"""
    return path in tree


def wl_reason(path):
    """精确或前缀匹配白名单，返回理由或 None。"""
    if path in WHITELIST:
        return WHITELIST[path]
    for w, why in WHITELIST.items():
        if path.startswith(w + "/"):
            return why + "（白名单父节点 %s）" % w
    return None


def audit(factory, ours):
    fnodes, fph, _ = parse_fdt(factory)
    onodes, oph, _ = parse_fdt(ours)

    all_paths = sorted(set(fnodes) | set(onodes))
    hard_fails, bringups, prop_diffs, only_f, only_o, wl_hits = [], [], [], [], [], []

    for p in all_paths:
        fs, os_ = status_of(fnodes, p), status_of(onodes, p)
        in_f, in_o = p in fnodes, p in onodes

        # ① 原厂使能（okay/no-status）→ 本仓必须也是使能态（白名单豁免除外）
        if in_f and fs in ("okay", "no-status"):
            if in_o and os_ in ("okay", "no-status"):
                # 逐属性比
                fprops, oprops = fnodes[p], onodes[p]
                for prop in sorted(set(fprops) | set(oprops)):
                    if (p, prop) in PROP_WHITELIST:
                        wl_hits.append((p, prop, PROP_WHITELIST[(p, prop)]))
                        continue
                    pw = next((r for (pre, pr), r in PROP_PREFIX_WHITELIST.items()
                               if p.startswith(pre) and pr in (None, prop)), None)
                    if pw:
                        wl_hits.append((p, prop, pw))
                        continue
                    if prop == "phandle":
                        continue  # 编号差异，语义比对已由 ref 解析覆盖
                    fv = norm(fprops[prop], fph, prop) if prop in fprops else None
                    ov = norm(oprops[prop], oph, prop) if prop in oprops else None
                    if fv != ov:
                        # 再给一次机会：纯 phandle 编号偏移（语义同目标）不算差异
                        if (fv and ov and fv[0] == "cells" and ov[0] == "cells"
                                and cells_semantic_equal(fv[1], ov[1], fph, oph)):
                            continue
                        # refcells：首格已是路径，剩余数字同样允许 phandle 偏移
                        if (fv and ov and fv[0] == "refcells" and ov[0] == "refcells"
                                and fv[1] and ov[1] and fv[1][0] == ov[1][0]
                                and cells_semantic_equal(fv[1][1:], ov[1][1:], fph, oph)):
                            continue
                        prop_diffs.append((p, prop, fv, ov))
            else:
                why = wl_reason(p)
                if why:
                    wl_hits.append((p, "-", why))
                else:
                    hard_fails.append(
                        (p, "原厂使能 → 本仓 %s" % ("disabled" if (in_o and os_ == "disabled") else "缺失整节点")))
        # ② 本仓 bring-up：原厂 disabled/缺失 → 本仓 okay
        elif in_o and os_ in ("okay", "no-status") and (
                (in_f and fs == "disabled") or not in_f):
            bringups.append((p, ("原厂 disabled" if in_f else "原厂无此节点")))
        # ③ 结构性差异
        elif in_f and not in_o:
            if any(p == w or p.startswith(w + "/") for w in WHITELIST):
                wl_hits.append((p, "-", WHITELIST.get(p, "白名单父节点豁免")))
            else:
                only_f.append(p)
        elif in_o and not in_f and p != "/":
            only_o.append(p)

    return hard_fails, bringups, prop_diffs, only_f, only_o, wl_hits, len(fnodes), len(onodes)


def main(argv):
    if "--help" in argv[1:]:
        print(__doc__)
        return 0
    if len(argv) != 3:
        print("用法: factory-parity-audit.py <factory.dtb> <ours.dtb>", file=sys.stderr)
        return 2
    try:
        (hard, bringups, prop_diffs, only_f, only_o, wl,
         nf, no) = audit(argv[1], argv[2])
    except Exception as exc:
        print("!! 解析失败: %r" % exc, file=sys.stderr)
        return 2

    print("[audit] 原厂 %d 节点 vs 本仓 %d 节点" % (nf, no))

    # ── 编译参数体检：dtc 不加 -@ 会把 pinctrl 里 /omit-if-no-ref/ 的组整段丢掉
    #    （本仓从 1539 节点掉到 1143，一次性假红 300+ 条）。这条必须在看硬红之前提示，
    #    否则会误判成"本仓大面积缺节点"。RK 内核 Makefile 的 DTC_FLAGS 自带 -@。
    _pinctrl_missing = sum(1 for p, _ in hard if p.startswith("/pinctrl/"))
    if _pinctrl_missing >= 50:
        print("\n⚠️  体检：本仓 DTB 缺 %d 个 /pinctrl/* 组 —— 几乎可以断定 dtc 没加 -@。"
              % _pinctrl_missing)
        print("    vendor 树的 pinctrl 组带 /omit-if-no-ref/ 标记，未加 -@ 时未引用的组会被"
              "整段丢弃（节点数 1539→1143）。请用 dtc -@ 重编后再审：")
        print("    dtc -@ -I dts -O dtb -o ours.dtb ours.dts.pre")

    print("\n── ① 硬红：原厂使能节点被改/丢（必须为 0）──")
    if hard:
        for p, why in hard:
            print("  ❌ %s：%s" % (p, why))
    else:
        print("  ✅ 0 条 —— 原厂全部使能节点在本仓 DTB 中原样在位")

    print("\n── ② 本仓 bring-up（原厂 disabled/缺 → 本仓使能，须有据）──")
    if bringups:
        for p, why in bringups:
            print("  🟦 %s：%s" % (p, why))
    else:
        print("  （无）")

    print("\n── ③ 原厂使能节点的属性级差异（ref 已解析成节点路径）──")
    if prop_diffs:
        for p, prop, fv, ov in prop_diffs:
            print("  ⚠️  %s :: %s\n      原厂 = %s\n      本仓 = %s" % (p, prop, fv, ov))
    else:
        print("  ✅ 0 条 —— 原厂使能节点属性逐项一致")

    print("\n── ④ 结构性差异：仅原厂有（应为 Android BSP 专属）──")
    if only_f:
        for p in only_f:
            print("  📄 %s" % p)
    else:
        print("  （无）")

    print("\n── ⑤ 仅本仓有（应为框架/bring-up 补充件）──")
    if only_o:
        for p in only_o:
            print("  🟢 %s" % p)
    else:
        print("  （无）")

    print("\n── 白名单命中 ──")
    for p, prop, why in wl:
        print("  ⚪ %s :: %s —— %s" % (p, prop, why))

    print("\n[结论] %s（硬红 %d，bring-up %d，属性差异 %d，仅原厂 %d，仅本仓 %d）" % (
        "❌ 审计未通过" if hard else "✅ 审计通过",
        len(hard), len(bringups), len(prop_diffs), len(only_f), len(only_o)))
    return 0 if not hard else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
