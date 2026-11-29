# docs-ref —— 资料与参考件

| 文件 | 是什么 | 用途 |
|---|---|---|
| `extracted.dts` | **旁证②**：DC_A588 板上实际运行 DTB 的反编译（8448 行，来源 AndroidOL/Archive-DC-A588 @ dtb-on-board/） | 节点路径 / status 的地面真相；`tools/board-parity-check.py` 的路径映射依据 |
| `build-t68m.yml` | T68M 线（linyueweia/lyw-OS）CI 工作流母本 | 仅参考；本仓正式工作流是 `../.github/workflows/build.yml` |

⚠️ `extracted.dts` 是反编译产物（phandle 为十六进制、无 label），只能当**旁证**，
不作为可编译源码；可编译的权威件是 `../patch/kernel/rk35xx-vendor-6.1/dt/`。
