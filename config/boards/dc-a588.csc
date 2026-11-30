# Rockchip RK3588 octa core, DingChang DC_A588 board（安卓广告机/直播机/NAS 多面手）
#   compatible: dcztl,dc-a588 / rockchip,rk3588
#   NET : 1x GbE (gmac0@fe1b0000 → eth0, RTL8211F, rgmii-rxid + tx_delay=0x43,
#         PHY 节点带 eee-broken-1000t 关 1000T EEE——vendor 6.1 的 stmmac 恒以
#         rx_clk_runs_in_lpi=0 调 phy_init_eee ⇒ LPI 停 xMII RX 时钟 ⇒ 静默丢帧)
#         + 1x RTL8111 GbE (pcie2x1l1@fe180000, 域3 bus 0x31 → 0003:31:00.0 → eth1；
#         r8169 不走 phylib，EEE/ASPM 由驱动自身兜底)
#   STO : eMMC 64G (sdhci@fe2e0000) + TF (sdmmc@fe2c0000) + SATA0 @fe210000（板上唯一原生 SATA）
#   USB : USB2 host ×2 组 + USB3.0 外置 A 座 (usbhost_dwc3_0@fcd00000)
#         + USB3.0 OTG 调试口 (dwc3_0@fc000000, dr_mode=host)；板上无 Type-C
#   DISP: HDMI0 + HDMI1 + HDMI-IN (hdmirx@fdee0000，256MB CMA 预留)；规格书无 DP 口
#   WLAN: 板载 AP6275P = **PCIe** WiFi 模组（P=PCIe / S=SDIO），宿主 pcie2x1l0@fe170000，
#         出厂即 okay（PERST#=GPIO1_PB4 + skip-scan-in-resume）⇒ DTS 不为 WiFi 做任何事。
#         固件 brcmfmac43752-pcie（brcm/brcmfmac43752-pcie.bin/.clm_blob/.txt）。
#   BT  : 原厂 uart8+wireless_bluetooth 均 okay；本项目不用蓝牙，DTS 末尾置 disabled
#         （同时释放 GPIO3_A2~A5 与 3 个 BT 控制脚，IO1=GPIO3_A0 因此恢复空闲）
#   PMIC: RK806 单体（SPI2 attach，rk806single@0）；RTC hym8563；音频 es8388；4G 座 = mini PCIe（USB 通道）
#
# ── 板级 DTS 的权威件与旁证 ──────────────────────────────────────────────
# 权威件：定昌 BSP 交付的 rk3588-dc-a588.dts/.dtsi/.dtb（已固化在本仓 factory/，附 SHA256SUMS，
#         板型 model="DCZTL DC A588"，源码重编与交付 dtb 属性差异 0）；
# 旁证  ：同仓 dtb-on-board/extracted.dts（板上实际运行 DTB 反编译，节点路径/status 以它为准）。
# 写法按 iNextOS 的 6.1 vendor BSP 内核适配（rk-6.1-rkr5.1），逐项差异见 README「板级 DTS 的对齐口径」。

BOARD_NAME="DC A588"
BOARD_VENDOR="dcztl"
BOARDFAMILY="rockchip-rk3588"
BOARD_MAINTAINER="linyueweia"
# RK806 单体 + 通用 RK3588 布局：generic defconfig 即可（官方 easepi-r2 同款选择）。
# 备选 rock-5b-rk3588_defconfig（H88K 用）——若 generic 在本板 U-Boot 阶段异常再换。
BOOTCONFIG="rk3588-generic_defconfig"
KERNEL_TARGET="vendor"

# 根文件系统发行版，与 CI 的 RELEASE=trixie、README 的「Debian trixie」钉死成同一份事实。
# 框架没有板级/家族默认 RELEASE（rockchip64_common.inc 与 rk3588 家族 conf 都不设），
# 不传就会停在交互选择 —— 漏传一次，本地产物就和 CI 产物不是同一个发行版。
declare -g RELEASE="trixie"

# 桌面开关：与官方 easepi-r2.csc 同值（FULL_DESKTOP 是框架废弃变量，lib/ 全仓无读取者）。
# 官方发布件同样是「csc 写 yes + CI 传 BUILD_DESKTOP=no」⇒ 产物是 CLI；本仓照抄。
FULL_DESKTOP="yes"
BOOT_LOGO="desktop"
BOOT_FDT_FILE="rockchip/rk3588-dc-a588.dtb"
BOOT_SCENARIO="spl-blobs"
BOOT_SOC="rk3588"

# 分区表：**msdos（MBR）**，不是 gpt —— T68M 线 2026-10-28 定案的移植（见 README §分区表）。
#   GPT 的备份头/last_usable_lba/保护 MBR count 全部按**镜像文件大小**算，dd 进更大的 TF 卡后
#   三者都指向镜像末尾而不是卡末尾：U-Boot 宽容照样引导（"能引导"不能当判据），
#   Linux 内核严格时直接拒表 → 卡上只出 mmcblkX、不出 p1 p2 → Waiting for root device。
#   MBR 没有这三个字段，任何容量的卡写进去都不需要再跑任何修补脚本。
#   本仓仍保留 tools/gpt-fix.py（含 --selftest）作兜底与回归判据，CI 发现 MBR 表时直接跳过。
IMAGE_PARTITION_TABLE="msdos"
BOOTFS_TYPE="fat"

# 扩展：本板依赖 istorenext + a588-roceos 两个扩展。CI 通过命令行
#   ENABLE_EXTENSIONS="istorenext,a588-roceos" 传入，本文件不再重复声明（避免与 CI 双写）。
# 本地构建必须自己带上，否则出来的镜像没有 roceos 网页后台、也没有 istorenext，且过程不报错：
#   ./compile.sh build BOARD=dc-a588 BRANCH=vendor RELEASE=trixie \
#     ENABLE_EXTENSIONS="istorenext,a588-roceos" BUILD_DESKTOP=no BUILD_MINIMAL=yes EXPERT=yes
#
# BUILD_MINIMAL=yes 是**必须**的（T68M 线 2026-10-28 定案，与官方发布件同口径）：
#   官方发布件文件名带 _minimal（框架 rootfs-to-image.sh:21 只有 yes 才加这个后缀）。
#   传 no 时框架会装 config/cli/<rel>/main/packages.additional 整份（958 包 vs 官方 718 包），
#   其中 avahi-autoipd（DHCP 失败塞 169.254 链路本地地址）与 unattended-upgrades
#   （后台自动升级并重启 dnsmasq/网络服务）会表现成"网口灯亮、下级设备拿不到 IP / 用几小时就掉"。
#   CI 已加硬断言：镜像文件名必须含 _minimal，且上述包不得出现在镜像的 dpkg 状态里。

# 网络栈：对齐官方标准镜像（官方 EasePi 实测 dpkg 里根本没有 network-manager）。
# 框架默认 BUILD_MINIMAL=no → NETWORKING_STACK=network-manager，会装并启用
# network-manager/netplan.io/chrony，与本板的 ifupdown-ng(networking.service)
# + roceos(建 br-lan1/挂口/写 dnsmasq 配置) + dnsmasq 抢管网口。
# 显式置 none（框架 main-config 的正式取值，走 "Not adding networking extensions" 分支）。
declare -g NETWORKING_STACK="none"

function post_family_tweaks__dc_a588_hold_dtb() {
	display_alert "$BOARD" "Prevent armbian-upgrade from removing our dtb" "info"
	chroot_sdcard apt-mark hold linux-dtb-vendor-rk35xx || true
	return 0
}

function post_family_tweaks__dc_a588_network_interfaces() {
	display_alert "$BOARD" "Renaming DC_A588 network interfaces to eth0/eth1" "info"

	# udev 规则与 /etc/eth_order 并用（官方 easepi-r2 同款做法）。
	# 顺序表必须与 DTS 里的网络拓扑一致：
	#   eth0 = fe1b0000 (gmac0，板上唯一 GMAC)
	#   eth1 = 0003:31:00.0 (RTL8111 @ pcie2x1l1@fe180000，linux,pci-domain=3、bus-range 0x30-0x3f
	#          ⇒ RTL8111 挂在 31:00.0；该 BDF 已对照 vendor dtsi 的 domain/bus-range 推导，
	#          实机若不符以 dmesg 为准改这里 —— udev 改名不生效时 eth1 会落到不可预测名)
	mkdir -p "${SDCARD}/etc/udev/rules.d/"
	cat <<- EOF > "${SDCARD}/etc/udev/rules.d/70-persistent-net.rules"
		SUBSYSTEM=="net", ACTION=="add", KERNELS=="fe1b0000.ethernet", NAME:="eth0"
		SUBSYSTEM=="net", ACTION=="add", KERNELS=="0003:31:00.0", NAME:="eth1"
	EOF

	echo "DEFAULT_INTERFACE=eth0" > "${SDCARD}/root/.default-network"
	echo "fe1b0000.ethernet,0003:31:00.0" > "${SDCARD}/etc/eth_order"
	return 0
}

# ── 预生成 /etc/network/interfaces（**不要**依赖 istorenext 首启脚本）──────────
# 事故（2026-11-30 实机）：刷完固件后 eth0/eth1 全部零流量、后台 192.168.100.1 打不开。
# 解剖镜像确认：/etc/network/interfaces **不存在**，/etc/systemd/network 为空，
# systemd-networkd 未启用、NetworkManager 未安装 ⇒ 全系统唯一网络机制是
# ifupdown-ng 的 networking.service（ExecStart=ifup -a），而 ifup -a 读不到配置
# 就**一个接口都不拉起**，全部保持 DOWN。
#
# 该文件的唯一生成者是上游 istorenext 扩展的 istorenext-init-network，它有三个致命性质：
#   ① 首启一次性：第一行就是 `systemctl disable istorenext-init-network`，跑挂一次永不重试；
#   ② 静默失败：[ -z "$DEFAULT_INTERFACE" ] && exit 0 —— 取不到网卡名就直接退出，
#      不写文件、不报错、退出码 0，systemd 认为它"成功"；
#   ③ 时序靠运气：依赖 fix-ifaces-name 先把 end0/enp* 改名成 eth0/eth1，而后者
#      After=systemd-udev-settle.service —— 这个服务在现行 systemd 里默认不启用，
#      改名的成败取决于 udev 枚举快慢。
#
# 因此本仓在构建期就把配置写死进镜像：即使 istorenext 那一次性脚本失败，网络照样起。
# 内容与 istorenext 生成结果逐字一致（含 auto lo），故其成功执行时覆盖亦无差异。
# 注意 eth1 不在此配置：首启由 roceos 接管（建 br-lan1 并挂口），此处只保证管理口可用。
function post_family_tweaks__dc_a588_prebake_interfaces() {
	display_alert "$BOARD" "Pre-baking /etc/network/interfaces (do NOT rely on one-shot istorenext script)" "info"

	mkdir -p "${SDCARD}/etc/network"
	cat <<- EOF > "${SDCARD}/etc/network/interfaces"
		# Generated at build time by dc-a588.csc (iNextOS board adaptation).
		# Keep in sync with istorenext-init-network output; eth0 carries the
		# management address 192.168.100.1 before roceos takes over.
		auto lo
		iface lo inet loopback

		auto eth0
		iface eth0 inet static
		    address 192.168.100.1
		    netmask 255.255.255.0
	EOF

	# 自证：文件必须落盘且含管理口段落（防 heredoc 缩进/变量展开把内容搞坏）
	[[ -f "${SDCARD}/etc/network/interfaces" ]] || \
		exit_with_error "/etc/network/interfaces not created"
	grep -q '^iface eth0 inet static$' "${SDCARD}/etc/network/interfaces" || \
		exit_with_error "/etc/network/interfaces missing 'iface eth0 inet static'"
	grep -q '^    address 192.168.100.1$' "${SDCARD}/etc/network/interfaces" || \
		exit_with_error "/etc/network/interfaces missing management address"
	grep -q '^auto eth0$' "${SDCARD}/etc/network/interfaces" || \
		exit_with_error "/etc/network/interfaces missing 'auto eth0'"
	return 0
}

# ── 对齐官方 R1/R2：smartmontools「包在、但不启用」（T68M 线 2026-10-29 实机取证定案）──
# 官方发布件实测该包存在但 multi-user.target.wants 里没有启用链接；Debian trixie 的
# preset 会在构建期自动生成链接，eMMC 不支持 SMART → smartd 退出码 17，
# systemctl --failed 长期挂一个红。修法＝只删启用链接、保留包（官方也发行该包）。
function post_family_tweaks__dc_a588_disable_smartmontools() {
	display_alert "$BOARD" "Align smartmontools with official image (package present, NOT enabled)" "info"
	rm -f "${SDCARD}/etc/systemd/system/multi-user.target.wants/smartmontools.service"
	rm -f "${SDCARD}/etc/systemd/system/smartd.service"
	if [ -e "${SDCARD}/etc/systemd/system/multi-user.target.wants/smartmontools.service" ] ||
	   [ -L "${SDCARD}/etc/systemd/system/multi-user.target.wants/smartmontools.service" ]; then
		exit_with_error "smartmontools enable link still present in image (official: package ships, NOT enabled)"
	fi
	if ! grep -q "^Package: smartmontools$" "${SDCARD}/var/lib/dpkg/status" 2>/dev/null; then
		exit_with_error "smartmontools package missing; official image ships it — disable only, do NOT uninstall"
	fi
	return 0
}
