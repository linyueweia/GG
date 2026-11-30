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
# 原则：白名单只装「语义确实不同、但影响可接受」的差异；凡是能靠归一化
# （phandle → 节点路径）消掉的，一律不进这个口袋。
#
# 2026-11-29 换基线（yifengyou @ 6990a20）后重新核对：本仓 DTS 与该基线**同源**
# （同一棵定昌 BSP 树），已不存在「Android 专属节点」「树版本差异」这类豁免需求。
# 实测把节点级、前缀级白名单全清空后跑一遍，硬红 0 / 仅原厂 0 / 仅本仓 0。
# 2026-11-30 起节点级白名单只装「有意关闭的原厂使能节点」（蓝牙两个），逐条写明理由；
# 其余一律保持空 —— 留着旧条目只会掩盖将来真正出现的问题。
WHITELIST = {
    # 2026-11-30：本项目不用蓝牙，主动关闭 BT 主机侧两个节点 —— 这是**有意关闭**
    # 原厂使能节点，不是丢失。判据仍然守「原厂使能必须使能」这条线，所以要逐个登记。
    "/wireless-bluetooth":
        "本仓增强 ③：本项目（软路由 + NAS）不用蓝牙。该节点 pinctrl-0 含 uart8m1_rtsn"
        "（GPIO3_A4），与 WiFi 若走 SDIO m1 的 CMD 同脚；关掉后释放 A2~A5 与 3 个 BT 控制脚。",
    "/serial@febb0000":
        "本仓增强 ③：蓝牙的 UART 主机侧（uart8/ttyS8）。规格书对外串口只有 ttyS0/S2/S3/S7，"
        "uart8 不对外；关掉它才能把 GPIO3_A2/A3/A5 从 uart8m1 复用里释放出来。",
    "/fiq-debugger":
        "2026-11-30 实机事故：内核 CONFIG_FIQ_DEBUGGER=y，该节点使能时会独占 uart2 并注册成"
        "ttyFIQ0，使 Armbian 的 console=ttyS2 静默失效、串口在内核接手后零输出。本仓 console"
        "走框架 ttyS2（见 &uart2），故必须关闭。不引导 Android，原厂 FIQ 通道无用。",
}

# 属性级白名单：原厂使能节点里允许不同的具体属性（path, prop）→ 理由
PROP_WHITELIST = {
    # 2026-11-30 实机事故（系统进不了 systemd、后台不可达）：原厂 /chosen/bootargs 里
    # 硬编码 root=PARTUUID=614e0000-0000（RK Android SDK 占位值）。U-Boot 只在 /chosen
    # **没有** bootargs 时才注入环境变量值，于是 Armbian boot.scr 的 root=UUID=<根分区>
    # 被盖掉 ⇒ initramfs 挂不到根 ⇒ 落到急救 shell。根分区 UUID 每次构建都变，不能写死。
    ("/chosen", "bootargs"):
        "本仓删除：由引导器按介质现场生成 bootargs（主线 rk3588-evb 同款）。"
        "写死的 root=PARTUUID=614e0000-0000 会盖掉 boot.scr 的 root=UUID=，导致挂根失败。",
    ("/chosen", "stdout-path"):
        "本仓新增：指向 uart2 @1500000，替代原厂 bootargs 里的 console=ttyFIQ0"
        "（fiq-debugger 已关闭，控制台改走 ttyS2）。",
    ("/ethernet@fe1b0000/mdio/phy@1", "eee-broken-1000t"):
        "本仓增强 ③：主动关闭 1000T 的 EEE。基线无此属性，而 vendor 6.1 的 stmmac 恒以 "
        "rx_clk_runs_in_lpi=0 调 phy_init_eee ⇒ clk_stop_enable=1 ⇒ LPI 期间停 xMII RX "
        "时钟 ⇒ 唤醒竞争失败即静默丢帧（carrier 仍 up、协商仍 1000M、错误计数不涨）。"
        "H88K 同 PHY 同内核实机定案；内核树另有 13 个 DTS 同写法。",
}

# 前缀级属性豁免：(节点前缀, 属性名或 None=任意属性) → 理由
PROP_PREFIX_WHITELIST = {}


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
        # /__symbols__ 是 dtc -@ 生成的 label 索引，不是硬件节点；它的成员只随
        # 「本仓多/少一个 label」变化，由 bring-up / 仅本仓两项已经覆盖，这里跳过。
        if p == "/__symbols__":
            continue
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
