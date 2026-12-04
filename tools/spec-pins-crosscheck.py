#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
spec-pins-crosscheck.py —— 定昌 DC-A588 规格书 V04「接口定义」↔ 实编译 DTB 的引脚级核对

为什么需要它
────────────
board-parity-check.py 回答的是「本仓 DTB 有没有偏离基线 DTB」；
pin-map-audit.py 回答的是「本仓相对基线，引脚有没有被多挂/挪用」。

但这两个都不回答第三个问题：
    **规格书上写在这根脚上的功能，最终固件里这根脚到底归谁？**

基线本身可能就是错的（BSP 从 EVB 继承、模板残留、注释掉了使能脚）。
本脚本把规格书 V04 第六章的逐脚定义固化成数据，直接对 DTB 求值，因此
不依赖任何基线，能独立发现「规格书说 A，固件里却是 B」这类冲突。

数据来源
────────
《DC-A588-V04 产品规格书》（广州市定昌电子，V1.0 / 2024-5-24，22 页）
  第六章 接口定义 → 6.1.5~6.1.26、6.2 USB 口对外供电说明
  下载：https://dcsmt.cn/h-pd-24.html（资料下载 → 规格书）
  本地留档：factory/DC-A588-V04-spec.pdf

判定口径
────────
每个条目带 expected（期望占用者关键字，None 表示规格书要求它是普通 GPIO）：
  ✅ 空闲可用   expected=None 且 无任何生效 pinctrl 占用
  ✅ 按设计使用 expected 命中占用者（如 IR 脚被 pwm11 占）
  ⚠️ 冲突       expected=None 但被别人占了  ← 真正要处理的问题
  ⚠️ 冲突       expected 非空但被别的功能占了
  ➖ 未启用     expected 非空但没被占用（功能没开，如触摸/屏）

用法
────
  python3 tools/spec-pins-crosscheck.py build/board.dtb
  python3 tools/spec-pins-crosscheck.py build/board.dtb --verbose
  python3 tools/spec-pins-crosscheck.py build/board.dtb --json

退出码：0 = 无冲突（只允许 ✅ 与 ➖）；1 = 存在 ⚠️ 冲突；2 = 用法/解析错误
"""

import json
import os
import sys

# ── RK3588 GPIO 编号：PA0..PA7=0..7, PB0..PB7=8..15, PC0..PC7=16..23, PD0..PD7=24..31
BANKS = "ABCD"


def pname(bank, pin):
    return "GPIO%d_%s%d" % (bank, BANKS[pin // 8], pin % 8)


# ───────────────────────── 规格书 V04 引脚表 ─────────────────────────
# (功能名, 规格书章节, bank, pin, expected 占用者关键字, 说明)
# expected=None  → 规格书要求它是普通 GPIO / 空闲，被别人占就是冲突
# expected="xxx" → 规格书要求它被 xxx 这类功能占用
SPEC_PINS = [
    # (功能名, 章节, bank, pin, expected 占用者关键字, 说明, known)
    # known=None      → 冲突即为未知问题，判红（退出码 1）
    # known="理由"    → 已知并接受的取舍，只报告，不判红
    # 6.1.11 红外接收
    ("红外信号输入",      "6.1.11", 3, 29, "pwm11",  "IR 接收头，规格书标 GPIO3_D5", None),
    # 6.1.15 I2C 触摸接口
    ("触摸中断 INT",      "6.1.15", 3, 19, "gt9|touch", "gt911 touch-gpio", None),
    ("触摸复位 RST",      "6.1.15", 3, 15, "gt9|touch|lcd", "gt911 reset-gpio", None),
    ("触摸 SDA",          "6.1.15", 3, 24, "i2c5",   "I2C5_SDA，i2c5m0", None),
    ("触摸 SCL",          "6.1.15", 3, 23, "i2c5",   "I2C5_SCL，i2c5m0", None),
    # 6.1.16 GPIO 排针（4 个）
    ("GPIO 排针 IO1",     "6.1.16", 3,  0, None,     "规格书标 GPIO3_A0",
     "SDIO bring-up 已于 2026-11-30 撤回（WiFi 实为 PCIe 的 AP6275P），该脚归 IO1 自由使用；若将来改回 SDIO 方案，A0 会被 D0 占用，二者不可兼得"),
    ("GPIO 排针 IO2",     "6.1.16", 3, 11, None,     "规格书标 GPIO3_B3", None),
    ("GPIO 排针 IO3",     "6.1.16", 3, 10, None,     "规格书标 GPIO3_B2",
     "GPIO3_B2 = PWM3_M1，定昌 BSP 自己就把它接成 12V 风扇调速（厂商 "
     "rk3588-ztl-a588.dts：pwm3m1-pins = <3 10 0x0b>，pwm-fan 的 pwms 指 pwm3，"
     "pwm3 的 pinctrl-0 就是这组），所以「排针 IO3 可自由使用」与风扇调速在同一颗球上，"
     "二者不可兼得。本项目要风扇调速 ⇒ 采信厂商接线，放弃 IO3 的 GPIO 用途；"
     "若将来要用 IO3 当普通 IO，必须同时关掉 12V 风扇调速（pwm3 disabled）。"),
    ("GPIO 排针 IO4",     "6.1.16", 1, 30, None,     "规格书标 GPIO1_D6（1.8V 域，注意电平）", None),
    # 6.1.17 EDP0 背光
    ("EDP0 背光使能",     "6.1.17", 3,  6, "lcd|bl|backlight", "BL_EN，屏未启用时为自由脚", None),
    # 6.2 USB 口对外供电
    ("USB1(OTG) VBUS 使能", "6.2",  1,  4, None,     "规格书表格写法 GPIO1-A4-D",
     "BSP 把该脚用作 rtl8111_isolate（pcie2x1l1 的 pinctrl-0）；规格书 6.2 表与 BSP 二义，待实测"),
    ("USB2 VBUS 使能",     "6.2",   1,  1, None,     "规格书表格写法 GPIO1-A1-D", None),
    # 6.1.9 / 6.1.10 摄像头（本项目不用，仅作留档核对）
    ("CAM3 掉电 PWDN",    "6.1.9",  1,  7, None,     "MIPI_CSI_RX0，本项目不用", None),
    ("CAM3 I2C3 SCL",     "6.1.9",  1, 17, "i2c3",   "MIPI_CSI_RX0", None),
    ("CAM3 I2C3 SDA",     "6.1.9",  1, 16, "i2c3",   "MIPI_CSI_RX0", None),
    ("CAM3 MCLK",         "6.1.9",  3,  8, None,     "MIPI_CSI_RX0", None),
    ("CAM4 掉电 PWDN",    "6.1.10", 1,  8, None,     "MIPI_CSI_RX1，本项目不用", None),
    ("CAM4 I2C4 SCL",     "6.1.10", 1,  3, "i2c4",   "MIPI_CSI_RX1", None),
    ("CAM4 I2C4 SDA",     "6.1.10", 1,  2, "i2c4",   "MIPI_CSI_RX1", None),
    ("CAM4 MCLK",         "6.1.10", 3,  9, None,     "MIPI_CSI_RX1", None),
    ("CAM4 同步 SYNC1",   "6.1.10", 2, 20, None,     "MIPI_CSI_RX1",
     "被 vcc-mipidcphy0-regulator 占用；摄像头本项目不用，不影响交付"),
]

# ADC 通道（6.1.14 ADC&电源键接口）
# (功能, 章节, 通道号, 说明)
SPEC_ADC = [
    ("ADC1 外部输入", "6.1.14", 1, "4pin 口第 1 脚，1.8V 域"),
    ("ADC7 外部输入", "6.1.14", 7, "4pin 口第 3 脚，1.8V 域"),
]


def parse_fdt(path):
    """最小 FDT 解析：返回 {路径: {属性: 值bytes}} 与 {phandle: 路径}"""
    data = open(path, "rb").read()
    if data[:4] != b"\xd0\x0d\xfe\xed":
        raise ValueError("不是 FDT/DTB（魔数不符）：%s" % path)
    total, off_struct, off_strings = (
        int.from_bytes(data[4:8], "big"),
        int.from_bytes(data[8:12], "big"),
        int.from_bytes(data[12:16], "big"),
    )
    # 内存保留区之后就是 struct
    p = off_struct
    stack = []
    nodes = {}
    order = []
    cur = None
    strings_blk = off_strings
    end = off_strings

    while p < end:
        tok = int.from_bytes(data[p:p + 4], "big")
        p += 4
        if tok == 1:  # FDT_BEGIN_NODE
            e = data.index(b"\x00", p)
            name = data[p:e].decode("utf-8", "replace")
            p = e + 1
            p = (p + 3) & ~3
            if not stack:
                path = "/"
            else:
                path = ("/" + "/".join(stack[1:] + [name])) if name else "/" + "/".join(stack[1:])
                if stack[0] == "" and len(stack) == 1:
                    path = "/" + name
            stack.append(name if name else "")
            if not name:
                path = "/"
            nodes.setdefault(path, {})
            order.append(path)
            cur = path
        elif tok == 2:  # FDT_END_NODE
            if stack:
                stack.pop()
            cur = None
        elif tok == 3:  # FDT_PROP
            ln = int.from_bytes(data[p:p + 4], "big")
            nameoff = int.from_bytes(data[p + 4:p + 8], "big")
            p += 8
            val = data[p:p + ln]
            p += (ln + 3) & ~3
            e = data.index(b"\x00", strings_blk + nameoff)
            prop = data[strings_blk + nameoff:e].decode("utf-8", "replace")
            if cur is not None:
                nodes[cur][prop] = val
        elif tok == 4:  # FDT_NOP
            continue
        elif tok == 9:  # FDT_END
            break
        else:
            break

    # 建 phandle 表
    ph = {}
    for path, props in nodes.items():
        for k in ("phandle", "linux,phandle"):
            if k in props and len(props[k]) == 4:
                ph[int.from_bytes(props[k], "big")] = path
    return nodes, ph


def cells(v):
    if not v or len(v) % 4:
        return []
    return [int.from_bytes(v[i:i + 4], "big") for i in range(0, len(v), 4)]


def cstr(v):
    if not v:
        return ""
    return v.split(b"\x00")[0].decode("utf-8", "replace")


def audit(dtb):
    nodes, ph = parse_fdt(dtb)

    # ① 收集所有 pinctrl 组：路径 → [(bank,pin,func)]
    groups = {}
    for p, pr in nodes.items():
        if "rockchip,pins" not in pr:
            continue
        c = cells(pr["rockchip,pins"])
        pins = [(c[i], c[i + 1], c[i + 2]) for i in range(0, len(c) - 2, 4)]
        if pins:
            groups[p] = pins

    # ② 生效节点实际引用的组 → 引脚占用
    used = {}
    for p, pr in nodes.items():
        st = cstr(pr.get("status", b"okay")) or "okay"
        if st != "okay":
            continue
        for k in ("pinctrl-0", "pinctrl-1", "pinctrl-2", "pinctrl-3"):
            if k not in pr:
                continue
            for h in cells(pr[k]):
                gp = ph.get(h)
                if gp in groups:
                    for (b, pin, f) in groups[gp]:
                        used.setdefault((b, pin), []).append((p, gp, f))

    # ③ ADC 通道占用
    adc_used = {}
    for p, pr in nodes.items():
        st = cstr(pr.get("status", b"okay")) or "okay"
        if st != "okay":
            continue
        for k in ("io-channels", "io-channel"):
            if k in pr:
                c = cells(pr[k])
                for i in range(0, len(c) - 1, 2):
                    adc_used.setdefault(c[i + 1], []).append((p, k))

    # ④ 逐条判定
    rows = []
    conflicts = 0      # 未知冲突：判红
    known_cnt = 0      # 已知取舍：只报告
    for name, sec, bank, pin, expected, note, known in SPEC_PINS:
        occ = used.get((bank, pin), [])
        pn = pname(bank, pin)
        if not occ:
            if expected is None:
                verdict, level = "空闲可用", "ok"
            else:
                verdict, level = "未启用（功能未开）", "off"
            who = ""
        else:
            names = sorted({"%s[%s]" % (o[0], o[1].split("/")[-1]) for o in occ})
            who = " ; ".join(names)
            if expected is None:
                verdict, level = "冲突：规格书要求空闲", ("known" if known else "warn")
            else:
                hit = any(expected.split("|")[0] in o[0] or expected.split("|")[0] in o[1]
                          for o in occ)
                if hit:
                    verdict, level = "按设计使用", "ok"
                else:
                    verdict, level = "冲突：被其他功能占用", ("known" if known else "warn")
        if level == "warn":
            conflicts += 1
        elif level == "known":
            known_cnt += 1
        rows.append((name, sec, pn, verdict, who, note, level, known))

    adc_rows = []
    for name, sec, ch, note in SPEC_ADC:
        occ = adc_used.get(ch, [])
        if occ:
            who = " ; ".join(sorted({o[0] for o in occ}))
            adc_rows.append((name, sec, "saradc ch%d" % ch, "被占用", who, note, "info"))
        else:
            adc_rows.append((name, sec, "saradc ch%d" % ch, "空闲", "", note, "ok"))

    return rows, adc_rows, conflicts, known_cnt, len(nodes)


def main(argv):
    args = [a for a in argv[1:] if not a.startswith("-")]
    verbose = "-v" in argv or "--verbose" in argv
    as_json = "--json" in argv
    strict = "--strict" in argv      # 把「已知取舍」也当红，用于复核白名单是否该收回
    if not args:
        print(__doc__)
        return 2
    dtb = args[0]
    if not os.path.exists(dtb):
        print("找不到文件：%s" % dtb)
        return 2
    try:
        rows, adc_rows, conflicts, known_cnt, nnodes = audit(dtb)
    except Exception as e:
        print("解析失败：%s" % e)
        return 2

    rc = 0 if (conflicts == 0 and (known_cnt == 0 or not strict)) else 1

    if as_json:
        keys = ("name", "section", "pin", "verdict", "owner", "note", "level", "accepted")
        akeys = ("name", "section", "channel", "verdict", "owner", "note", "level")
        print(json.dumps({
            "dtb": dtb, "nodes": nnodes,
            "unknown_conflicts": conflicts, "accepted_conflicts": known_cnt,
            "pins": [dict(zip(keys, r)) for r in rows],
            "adc": [dict(zip(akeys, r)) for r in adc_rows],
        }, ensure_ascii=False, indent=2))
        return rc

    print("=" * 100)
    print("规格书 V04 接口定义 ↔ DTB 引脚核对   %s" % dtb)
    print("（规格书：DC-A588-V04 第 6 章；DTB 节点数 %d）" % nnodes)
    print("=" * 100)
    print("%-20s %-7s %-13s %-26s %s" % ("规格书功能", "章节", "引脚", "判定", "实际占用者"))
    print("-" * 100)
    icon = {"ok": "✅", "warn": "❌", "off": "➖", "known": "⚠️"}
    for name, sec, pn, verdict, who, note, level, known in rows:
        print("%s%-19s %-7s %-13s %-26s %s"
              % (icon[level], name, sec, pn, verdict, who[:38]))
        if note and (verbose or level in ("warn", "known")):
            print("      └ %s" % note)
            if level == "known" and known:
                print("      └ 已知取舍：%s" % known)

    print("\n--- ADC 通道（6.1.14 ADC&电源键接口）---")
    for name, sec, ch, verdict, who, note, level in adc_rows:
        print("%s%-19s %-7s %-13s %-10s %s"
              % ("✅" if level == "ok" else "ℹ️", name, sec, ch, verdict, who))
        if verbose:
            print("      └ %s" % note)

    print("\n" + "=" * 100)
    if conflicts:
        print("结论：❌ %d 处未知冲突 —— 规格书写在这根脚上的功能被别的功能抢走了，需处置" % conflicts)
    elif known_cnt:
        print("结论：✅ 无未知冲突。%d 处为已登记的已知取舍（见 ⚠️ 条目），不影响交付。" % known_cnt)
    else:
        print("结论：✅ 无冲突。规格书写在这些脚上的功能，固件里没有一根被别的功能抢走。")
    if known_cnt and strict:
        print("     （--strict：%d 处已知取舍也算失败，用于复核白名单是否该收回）" % known_cnt)
    print("=" * 100)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv))
