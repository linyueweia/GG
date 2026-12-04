#!/usr/bin/env python3
"""引脚级全树对照（出厂 DTB ↔ 本仓 DTB）。

为什么需要它：factory-parity-audit.py 按【节点】比属性，能发现"节点丢/属性改"，
但发现不了"同一个功能被挪到了别的脚"或"这个脚现在没人管了"这类**引脚错位**
——2026-11-29 的 work_led（出厂 GPIO3_B7 → 本仓 GPIO4_B0）就是这么漏过去的。

本工具做三件事，全部按 (bank,pin) 归一，不依赖宏写法：

  A. 出厂有 GPIO 消费者、本仓没有         → 漏配（该脚悬空）
  B. 本仓有、出厂没有                     → 新增/挪用（须有据）
  C. 同 pin 两边用途不同                  → 功能错位（最高危）

用法：
  pin-map-audit.py <出厂.dtb> <本仓.dtb>
  pin-map-audit.py --selftest

退出码：0 = A 类 0 且无 C 类功能错位；1 = 存在「出厂脚悬空」或「同脚被换用途」。
B 类（本仓新脚）与 C 类的「同脚复用」只报告不判红 —— 本板无屏/无摄像头等
合理差异很多，需人工判读；但**出厂原有消费者被移除**一定判红。
"""
import importlib.util
import os
import sys

_dir = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("bpc", os.path.join(_dir, "board-parity-check.py"))
_bpc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_bpc)

BANK = {
    "/pinctrl/gpio@fd8a0000": 0, "/pinctrl/gpio@fec20000": 1,
    "/pinctrl/gpio@fec30000": 2, "/pinctrl/gpio@fec40000": 3,
    "/pinctrl/gpio@fec50000": 4,
}
LET = "ABCD"
# 非 GPIO 消费的引用类属性（中断/时钟/复位等，形状与 gpio 三格相同，必须排除）
SKIP = {
    "clocks", "interrupts", "interrupts-extended", "interrupt-parent", "phys",
    "power-domains", "resets", "reset-names", "assigned-clocks",
    "assigned-clock-rates", "clock-names", "dma-names", "pinctrl-names",
    "pinctrl-0", "pinctrl-1", "pinctrl-2", "pinctrl-3", "phandle", "reg",
    "io-channels", "io-channel-names", "pwms", "dmas", "mboxes",
}
# 只认这几种合法 flag（ACTIVE_HIGH=0/LOW=1、IRQ_TYPE_EDGE_RISING=1 等）
FLAGS = {0, 1, 2, 4, 8}


def pn(bank, pin):
    return "GPIO%d_%s%d" % (bank, LET[pin // 8], pin % 8)


def tables(dtb):
    nodes, ph, _ = _bpc.parse_fdt(dtb)
    gpio = {}
    for path, props in nodes.items():
        for prop, val in props.items():
            if prop in SKIP:
                continue
            try:
                c = _bpc.cells(val)
            except Exception:
                continue
            for i in range(len(c) - 2):
                t = ph.get(c[i])
                if t not in BANK:
                    continue
                pin, flag = c[i + 1], c[i + 2]
                if 0 <= pin < 32 and flag in FLAGS:
                    gpio.setdefault((BANK[t], pin), set()).add("%s::%s" % (path, prop))
    return gpio


def compare(ref, our):
    a = {k: v for k, v in ref.items() if k not in our}
    b = {k: v for k, v in our.items() if k not in ref}
    c = {k: (ref[k], our[k]) for k in ref if k in our and ref[k] != our[k]}
    return a, b, c


def main(argv):
    if len(argv) == 2 and argv[1] == "--selftest":
        # 合成两棵最小树：出厂 LED 在 GPIO3_B7，本仓挪到 GPIO4_B0 → 必须报 C
        import tempfile
        tmp = tempfile.mkdtemp(prefix="pinmap-")
        def mk(led_bank_ph, led_pin, node="/leds/work"):
            tree = {
                "/": {},
                "/pinctrl": {},
                "/pinctrl/gpio@fec40000": {"phandle": _bpc._p32(0x06)},
                "/pinctrl/gpio@fec50000": {"phandle": _bpc._p32(0x02)},
                "/leds": {},
                node: {"gpios": _bpc._p32(led_bank_ph, led_pin, 0)},
            }
            p = os.path.join(tmp, "t%d%s.dtb" % (led_pin, node.replace("/", "_")))
            open(p, "wb").write(_bpc.build_dtb(tree))
            return p
        f = tables(mk(0x06, 15))   # 出厂 GPIO3_B7
        o = tables(mk(0x02, 8))    # 本仓 GPIO4_B0
        a, b, cc = compare(f, o)
        # 换脚 = 出厂脚消失（A）+ 本仓新脚（B）；C 只在"同脚换用途"时出现
        ok1 = (len(a) == 1 and len(b) == 1 and not cc)
        # 同脚换消费者：出厂 /leds/work，本仓改成 /leds/aux ⇒ C1 必须 = 1
        a2, b2, cc2 = compare(tables(mk(0x02, 8, "/leds/work")),
                             tables(mk(0x02, 8, "/leds/aux")))
        c_shift2 = {k: v for k, v in cc2.items() if not v[0] <= v[1]}
        ok2 = (not a2 and not b2 and len(c_shift2) == 1)
        ok = ok1 and ok2
        print("%s selftest：换脚[出厂脚消失 %d / 本仓新脚 %d / 同脚改用途 %d]（期望 1/1/0）；"
              "同脚换消费者 C1=%d（期望 1）"
              % ("✅" if ok else "❌", len(a), len(b), len(cc), len(c_shift2)))
        return 0 if ok else 1

    if len(argv) != 3:
        print(__doc__)
        return 2
    ref = tables(argv[1])
    our = tables(argv[2])
    a, b, c = compare(ref, our)

    print("=== A. 出厂有 GPIO 消费者、本仓没有（该脚悬空）===")
    for k in sorted(a):
        mark = "✅" if k in EXPECTED_DROP else "❌"
        print("  %s %-10s 出厂: %s" % (mark, pn(*k), " , ".join(sorted(a[k]))))
        if k in EXPECTED_DROP:
            print("     依据: %s" % EXPECTED_DROP[k])
    a_unreg = {k: v for k, v in a.items() if k not in EXPECTED_DROP}
    print("  —— 小计 %d（已登记 %d，未登记 %d）"
          % (len(a), len(a) - len(a_unreg), len(a_unreg)))

    print("\n=== B. 本仓有、出厂没有（新增/挪用，须有据）===")
    for k in sorted(b):
        print("  %-10s 本仓: %s" % (pn(*k), " , ".join(sorted(b[k]))))
    print("  —— 小计 %d" % len(b))

    print("\n=== C. 同 pin 两边用途不同 ===")
    # C1 = 出厂消费者被移除（功能错位，判红）；C2 = 出厂消费者仍在、本仓多挂一个
    # 同脚复用（例如 GPIO0_C4：WIFI,poweren_gpio + sdio-pwrseq::reset-gpios），只报告。
    c_shift = {k: v for k, v in c.items() if not v[0] <= v[1]}
    c_reuse = {k: v for k, v in c.items() if v[0] <= v[1]}
    print("--- C1. 出厂消费者被移除（功能错位，必须为 0）---")
    for k in sorted(c_shift):
        mark = "✅" if k in EXPECTED_SHIFT else "❌"
        print("  %s %-10s\n     出厂: %s\n     本仓: %s"
              % (mark, pn(*k), " , ".join(sorted(c_shift[k][0])),
                 " , ".join(sorted(c_shift[k][1]))))
        if k in EXPECTED_SHIFT:
            print("     依据: %s" % EXPECTED_SHIFT[k])
    c_shift_unreg = {k: v for k, v in c_shift.items() if k not in EXPECTED_SHIFT}
    print("  —— 小计 %d（已登记 %d，未登记 %d）"
          % (len(c_shift), len(c_shift) - len(c_shift_unreg), len(c_shift_unreg)))
    print("--- C2. 同脚复用（出厂消费者仍在，本仓多挂；须有据）---")
    unregistered = {k: v for k, v in c_reuse.items() if k not in EXPECTED_REUSE}
    for k in sorted(c_reuse):
        print("  %s %-10s\n     出厂: %s\n     本仓: %s"
              % ("✅" if k in EXPECTED_REUSE else "❌", pn(*k),
                 " , ".join(sorted(c_reuse[k][0])),
                 " , ".join(sorted(c_reuse[k][1]))))
        if k in EXPECTED_REUSE:
            print("     依据: %s" % EXPECTED_REUSE[k])
        else:
            print("     依据: 未登记 —— 要么补一条 EXPECTED_REUSE，要么改回单消费者")
    print("  —— 小计 %d（已登记 %d，未登记 %d）"
          % (len(c_reuse), len(c_reuse) - len(unregistered), len(unregistered)))
    return 1 if (a_unreg or c_shift_unreg or unregistered) else 0


# A 类登记：{(bank, pin): 理由}。出厂脚在本仓"没有消费者"通常是漏接，只有
# 「实机证明出厂登记本身就是错的」才允许登记 —— 登记后仍打印，但不再判红。
# C1 类登记：{(bank, pin): 理由}。出厂在同一脚挂了多个消费者，本仓只去掉其中一个
# （其余保留）—— 若去掉的那个是出厂错标，也必须登记，否则 C1 恒红会让门禁失去意义。
EXPECTED_SHIFT = {
    (3, 15): "GPIO3_B7：出厂同脚挂了两个消费者 —— /i2c@fead0000/ts@14::reset-gpio"
             "（GT911 触摸复位）与 /leds/work::gpios（面板灯）。2026-12-04 实机双向取证"
             "（拉低灯灭、拉高灯亮；heartbeat 时 brightness 在 0/1 跳；debugfs 里 "
             "`gpio-8 (work)` 在 GPIO4_B0）证明面板灯实际接 GPIO4_B0，出厂把灯错标在 B7。"
             "本仓把 LED 移到 GPIO4_B0 后，B7 只剩 GT911 复位 —— 少掉的这个 LED 消费者"
             "正是要纠正的那条错标，故 C1 计 1 属正确结果。",
}
EXPECTED_DROP = {
    (3, 15): "GPIO3_B7 出厂登记为 /leds/work`gpios`，但 2026-12-04 实机双向取证"
             "（拉低灯灭、拉高灯亮；heartbeat 时 brightness 在 0/1 跳）证明面板灯"
             "实际接在 GPIO4_B0。GPIO3_B7 是 GT911 触摸屏 reset（本板无屏，i2c5 "
             "disabled），不可能是指示灯 ⇒ 出厂这颗脚的 LED 消费者属错标，本仓移除是纠错。",
}

# C2 同脚复用登记：{(bank, pin): 理由}。命中＝已核对过、语义不冲突；
# 未登记的同脚复用一律判红（"须有据"要落到代码里，不能只写在文档里）。
EXPECTED_REUSE = {
    (4, 8): "GPIO4_B0：出厂只挂 vcc5v0-host::gpio（USB host 5V 使能），本仓把该脚"
            "交给 /leds/work，同时保留 vcc5v0-host 节点但置 status=disabled —— disabled "
            "的 regulator-fixed 不会 probe、不会驱动该脚（实机 debugfs 里只有 "
            "`gpio-8 (work) out hi`，没有 vcc5v0-host 消费者），故不构成争用。"
            "留节点是为了让出厂审计能逐条对照，不是为了启用它。",
    (0, 20): "GPIO0_C4 = WiFi REG_ON：WIFI,poweren_gpio 与 sdio-pwrseq::reset-gpios "
             "同指此脚，是 RK3588 EVB 官方写法（pwrseq 在 mmc 枚举前拉复位，poweren "
             "供 wlan-platdata 上电时序用）。两者共用同一电平语义，不构成争用；"
             "本仓的实现是把 pwrseq 的 pinctrl-0 直接指向原厂 wifi_poweren_gpio，"
             "没有另建同脚 pinctrl。",
    (4, 5): "GPIO4_A5 = 5V 风扇电源使能（本仓 /vcc5v0-fan）。出厂同脚登记在定昌私有节点 "
            "/ztl_upan_data::fun_gpios（compatible = ztl-upan-data，给 USB-UPAN 硬盘"
            "供电），但该驱动不在 Armbian/iNextOS 内核树里：实机 `lsmod` 无 upan 模块，"
            "debugfs 里该脚只有 `gpio-133 (vcc5v0-fan) out hi` 一个消费者 —— 出厂登记"
            "在本固件里没有任何消费者，故不构成争用。",
            # ↑ 依据来自 2026-12-04 实机（192.168.11.177）取证：
            #   fdtget /ztl_upan_data fun_gpios → 243 5 0（243 = gpio4 控制器）
            #   grep gpio-133 /sys/kernel/debug/gpio → 单一消费者 vcc5v0-fan
}


if __name__ == "__main__":
    sys.exit(main(sys.argv))
