# DC_A588 (Rockchip RK3588) board config for iNextOS build
# TODO(v0): family 名以框架 jjm2473/armbian-easepi easepi-v26.02 分支为准
#   —— 参考 config/boards/hinlink-h88k.csc 所用的 BOARDFAMILY（RK3588 vendor 6.1）
# BOARD_NAME / BOOT_FDT_FILE / KERNEL_TARGET 等字段逐项对齐 H88K 后再定稿。

BOARD_NAME="dc-a588"
BOARDFAMILY="rk3588-vendor-6.1"        # TODO: 以框架实际 family 名为准（勿照抄，需核对）
BOARD_MAINTAINER=""

# 参照 lyw-OS 口径：
RELEASE=trixie                          # 钉死与官方 minimal 同口径
BUILD_DESKTOP=no                        # 关桌面（NAS 定位）

# 引导
BOOT_FDT_FILE="rockchip/rk3588-dc-a588.dtb"   # fdtfile = 唯一换板开关
# BOOT_TARGETS 首位 TF 卡（mmc1），写卡零步骤验证后固化 eMMC

# 分区（T68M 定案：MBR 结构性根除 GPT 大卡陷阱）
IMAGE_PARTITION_TABLE="msdos"

# 包集合（T68M 定案：必须与官方 minimal 同口径）
BUILD_MINIMAL=yes

# TODO(v1)：网口重命名 udev（eth_order）、默认网口 —— 按 A588 双千兆 GMAC 命名实测后补
# TODO(v1.5)：ENABLE_EXTENSIONS="istorenext,a588-roceos"（扩展白名单，T68M 教训：漏写则扩展整段不加载）
