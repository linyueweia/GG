# docs-ref —— 资料与参考件

| 文件 | 是什么 | 用途 |
|---|---|---|
| `extracted.dts` | **EVB7 公版 DTB 的反编译**（8448 行，来源 AndroidOL/Archive-DC-A588 @ `dtb-on-board/`）。根节点 `model = "Firefly roc-rk3399-pc PLUS"` —— **不是定昌 DC_A588 的出厂件** | 仅用于查节点路径 / 属性名（RK3588 通用部分）；**不可作引脚、LED、电源轨、status 的依据** |
| `build-t68m.yml` | T68M 线（linyueweia/lyw-OS）CI 工作流母本 | 仅参考；本仓正式工作流是 `../.github/workflows/build.yml` |

## ⚠️ 使用前必读

1. **本板的出厂真值是**：`linyueweia/DC-A588` → `armbian-conf/dc-a588-bsp-dts/`
   下的 `rk3588-dc-a588.dts` + `.dtsi` + `.dtb`（三件套互相印证，重编属性差异 0）。
   详见仓库根 `README.md` 第十节。
2. `extracted.dts` 曾被误当作"板上实际运行 DTB"，据此得出的 LED / 风扇 / 电源轨
   结论**全部是错的**，已逐条回退。教训：反编译件先看根节点 `model` 再谈依据。
3. 反编译产物 phandle 是十六进制、无 label，也不可直接编译；能编译的只有
   `../patch/kernel/rk35xx-vendor-6.1/dt/` 下的 dts/dtsi。
