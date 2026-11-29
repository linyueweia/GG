# factory —— 定昌 DC_A588 出厂设备树（权威件，只读）

来源：`github.com/linyueweia/DC-A588` → `armbian-conf/dc-a588-bsp-dts/`
（定昌 BSP 交付件，板型 `model = "DCZTL DC A588"`）。

| 文件 | 大小 | SHA-256 |
|---|---|---|
| `rk3588-dc-a588.dts` | 22,303 B / 997 行 | `ccfdd09f7f1dd3b7d2c5fb7e5d70c602f908c7555f174395c84df39cf9bed7d2` |
| `rk3588-dc-a588.dtsi` | 8,523 B / 521 行 | `b7fca008c970ea1484e354e2b09b5e70f96519c442ea96469ded9ee66dc05103` |
| `rk3588-dc-a588.dtb` | 275,002 B / 1,536 节点 | `c9e09906e3ddf9338df840d45211a1314838f5b7fad5e243558029f04b0ce89f` |

## 同源自证（一次性、可复现）

三件套放进 vendor 6.1 上游树重编：`cpp -nostdinc -I include -I arch/arm64/boot/dts/rockchip -undef -D__DTS__ -x assembler-with-cpp`
+ `dtc -@ -I dts -O dtb` → 275,106 B / 1,537 节点，与交付 `.dtb` 做全树语义审计，
**属性差异 0**（多出的 1 个节点是 `-@` 生成的 `__symbols__`）。
⇒ 这份 `.dts` 就是这份 `.dtb` 的源码，两个都可以当源码级真值。

## 使用规则

1. **CI 与本地审计一律用本目录的 `.dtb`**，不再用 `../docs-ref/extracted.dts`
   （那是 EVB7 公版，`model = "Firefly roc-rk3399-pc PLUS"`，见 `../README.md` 第十节）。
2. **本目录只读**：任何"与出厂不一致"的改动都发生在
   `../patch/kernel/rk35xx-vendor-6.1/dt/`，不在这里改。
3. 改动这三件套 = 换权威件，必须同步更新本文件的 SHA-256 并在提交信息里说明来由。
