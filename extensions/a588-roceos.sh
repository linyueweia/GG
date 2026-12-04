#!/usr/bin/env bash
# ══════════════════════════════════════════════════════════════════════════
# DC_A588 板级扩展：装入 roceos 网页后台（iNextOS 网页管理界面）
#
# 移植自 T68M 线 extensions/t68m-roceos.sh（已实机验证），改动仅三处：
#   ① 函数名/提示换 a588 前缀；② WiFi 固件段保留（载荷内的 aic8800 目录无害，
#      本板 WiFi 为 AP6275P = PCIe 模组（不是 SDIO）。**驱动是 bcmdhd，不是 brcmfmac**：
#      vendor 6.1 树的 brcmfmac pcie.c 固件表里没有 BRCM_CC_43752（21 个 entry，
#      最新到 4378），而 CONFIG_BCMDHD_PCIE=y 才是 Rockchip 给 AP6XXX 用的通道；
#      bcmdhd 的固件路径是 /lib/firmware/ap6275p/{fw_bcmdhd.bin,nvram.txt}，
#      与 armbian-firmware 实际文件名不同，故此处建软链补齐）；
#   ③ 其余逻辑（服务启用手法、更新防护、ttyFIQ0 收尾）逐行同源。
#
# 为什么用扩展 + post_post_debootstrap_tweaks 这个早期钩子：
#   官方 istorenext 扩展就是在这一阶段启用服务的。T68M 线实测在
#   customize-image.sh 阶段用 `ln -sf` 建的 multi-user.target.wants 链接，
#   钩子内自检通过、但最终镜像里链接消失（被后续流程清掉）。
#   改用官方同款阶段后链接可留存。
#
# 装的东西（与官方 EasePi 镜像逐项一致）：
#   /opt/roceos、/opt/roceos-ai、roceos{,-ai,-vision}.service（并启用）、
#   nginx 站点+证书（移除 default 站点）、Flask 栈
# ══════════════════════════════════════════════════════════════════════════

# 载荷 sha256（必须与 official-roceos.txt 的 payload_sha256 同值，CI 有断言）
ROCEOS_PAYLOAD_SHA256="cc645987c8a356644a509a50646effe4205f70c5cb85d1ce900a9e7c0a41db75"

function post_post_debootstrap_tweaks__a588_roceos() {
	display_alert "Installing roceos web UI (DC_A588)" "$EXTENSION" "info"

	local payload="${USERPATCHES_PATH}/overlay/roceos-payload.tar.gz"
	[[ -f "$payload" ]] || exit_with_error "roceos payload not found: ${payload}"
	# 指纹固定断言：不留"以为改了其实没改"的余地
	echo "${ROCEOS_PAYLOAD_SHA256}  ${payload}" | sha256sum -c - || exit_with_error "roceos payload sha256 mismatch"

	local stage
	stage="$(mktemp -d)"
	tar xzf "$payload" -C "$stage"
	for f in opt/roceos/roceos opt/roceos/www/index.html opt/roceos-ai/server.py \
		etc/systemd/system/roceos.service etc/nginx/sites-available/roceos.conf \
		etc/nginx/ssl/roceos.key; do
		[[ -e "${stage}/${f}" ]] || exit_with_error "payload missing ${f}"
	done

	# ── 应用本体 ────────────────────────────────────────────────
	mkdir -p "${SDCARD}/opt" "${SDCARD}/storage"
	rm -rf "${SDCARD}/opt/roceos" "${SDCARD}/opt/roceos-ai"
	cp -a "${stage}/opt/roceos" "${stage}/opt/roceos-ai" "${SDCARD}/opt/"
	mkdir -p "${SDCARD}/opt/roceos/data" "${SDCARD}/opt/roceos/logs"
	chmod +x "${SDCARD}/opt/roceos/roceos" "${SDCARD}/opt/roceos/roceos-vision" 2>/dev/null || true
	for b in "${SDCARD}"/opt/roceos/bin/*; do [[ -e "$b" ]] && chmod +x "$b"; done
	chown -R root:root "${SDCARD}/opt/roceos" "${SDCARD}/opt/roceos-ai" "${SDCARD}/storage"

	# ── systemd 服务 ───────────────────────────────────────────
	for s in roceos.service roceos-ai.service roceos-vision.service; do
		cp -a "${stage}/etc/systemd/system/${s}" "${SDCARD}/etc/systemd/system/"
		if ! grep -q '^\[Install\]' "${SDCARD}/etc/systemd/system/${s}"; then
			printf '\n[Install]\nWantedBy=multi-user.target\n' >> "${SDCARD}/etc/systemd/system/${s}"
		fi
	done

	# ── nginx 站点与证书（default 站点必须移除：它与 roceos.conf 抢 default_server）──
	mkdir -p "${SDCARD}/etc/nginx/ssl" "${SDCARD}/etc/nginx/sites-available" "${SDCARD}/etc/nginx/sites-enabled"
	cp -a "${stage}/etc/nginx/ssl/roceos.crt" "${stage}/etc/nginx/ssl/roceos.key" "${SDCARD}/etc/nginx/ssl/"
	cp -a "${stage}/etc/nginx/sites-available/roceos.conf" "${SDCARD}/etc/nginx/sites-available/"
	ln -sf /etc/nginx/sites-available/roceos.conf "${SDCARD}/etc/nginx/sites-enabled/roceos.conf"
	rm -f "${SDCARD}/etc/nginx/sites-enabled/default"

	# ── 载荷内置固件目录（如有）──────────────────────────────────
	# 本板 WiFi = 板载 AP6275P（P=PCIe 版，宿主 pcie2x1l0），**不走 SDIO**。
	#
	# 驱动事实（vendor 6.1 源码逐行核对，别按主线经验想当然）：
	#   · brcmfmac 不行：drivers/net/wireless/broadcom/brcm80211/brcmfmac/pcie.c
	#     的 brcmf_pcie_fwnames[] 共 21 项（43602/4366C/4350/4356/4358/4359/4364/
	#     4365/4366/4371/4378/4355…），**没有 43752**；即便 PCIe 枚举到，
	#     也只会报 "unsupported chip"。brcm/brcmfmac43752-pcie.* 在这个内核里是死文件。
	#   · bcmdhd 才是通道：CONFIG_BCMDHD_PCIE=y，fw 路径写死在
	#     CONFIG_BCMDHD_FW_PATH="/lib/firmware/ap6275p/fw_bcmdhd.bin"
	#     CONFIG_BCMDHD_NVRAM_PATH="/lib/firmware/ap6275p/nvram.txt"
	#     而 armbian-firmware 里实际叫 fw_bcm43752a2_pcie_ag.bin / nvram_AP6275P.txt
	#     （nvram_ap6275p.txt 只是个内容为 "nvram_AP6275P.txt" 的转发占位）。
	#   ⇒ 不补这两个名字，bcmdhd probe 必然 "Direct firmware load failed"，
	#     而 PCIe 设备已被它占住，brcmfmac 也没机会接管 → WiFi 永久不可用。
	# 补法＝同目录建软链（不改 armbian-firmware 内容，升级不会覆盖）。
	if [[ -d "${stage}/lib/firmware/aic8800" ]]; then
		mkdir -p "${SDCARD}/lib/firmware"
		cp -a "${stage}/lib/firmware/aic8800" "${SDCARD}/lib/firmware/"
	fi

	# ── AP6275P：给 bcmdhd 补齐它点名的两个文件名 ────────────────
	APFW="${SDCARD}/lib/firmware/ap6275p"
	if [[ -d "$APFW" ]]; then
		[[ -e "$APFW/fw_bcmdhd.bin" ]] || ln -sf fw_bcm43752a2_pcie_ag.bin "$APFW/fw_bcmdhd.bin"
		[[ -e "$APFW/nvram.txt" ]]      || ln -sf nvram_AP6275P.txt          "$APFW/nvram.txt"
	fi

	# ── Flask 栈（roceos-ai 用）：apt 优先，失败回退载荷内文件 ────
	chroot_sdcard apt-get install -y -qq python3-flask python3-werkzeug python3-jinja2 \
		python3-itsdangerous python3-markupsafe python3-blinker || true
	# 注意：框架的 chroot_sdcard 以 "$*" 拼串后交给 bash -c，引号会被吃掉，
	# 因此必须把「整条命令」作为一个参数传入（否则 python 只收到 -c import → SyntaxError）。
	local flask_test="python3 -c 'import flask, werkzeug, jinja2, itsdangerous, markupsafe, blinker'"
	local flask_out
	if ! flask_out=$(chroot_sdcard "$flask_test" 2>&1); then
		display_alert "Flask stack not importable (apt had no DNS): ${flask_out##*$'\n'}" "$EXTENSION" "warn"
		mkdir -p "${SDCARD}/usr/lib/python3/dist-packages"
		cp -a "${stage}/usr/lib/python3/dist-packages/." "${SDCARD}/usr/lib/python3/dist-packages/"
		flask_out=$(chroot_sdcard "$flask_test" 2>&1) || \
			exit_with_error "Flask stack still not importable after payload fallback: ${flask_out##*$'\n'}"
		display_alert "Flask stack OK after payload fallback" "$EXTENSION" "info"
	fi

	rm -rf "$stage"

	# ── 网卡：全部走设备树（官方写法），扩展不装任何网卡运行时补丁件 ──
	# eth0 = gmac0（rgmii-rxid + tx_delay=0x43，定昌出厂实测值，全在 DTS 里；
	#        PHY 节点带 eee-broken-1000t 关 1000T 的 EEE —— vendor 6.1 的 stmmac
	#        恒以 rx_clk_runs_in_lpi=0 调 phy_init_eee，LPI 期间停 xMII RX 时钟，
	#        唤醒竞争失败即静默丢帧）；
	# eth1 = RTL8111（PCIe 2x1l1，驱动 r8169 内建；不走 phylib，EEE/ASPM 由
	#        驱动自身兜底）。与 iNextOS 官方板级（easepi-r1/r2/h88k）一致：
	#        **没有任何网卡运行时服务**。

	# ── 启用服务 ──────────────────────────────────────────────────────
	# 不用 chroot_sdcard systemctl enable：T68M 线实测在构建容器里
	# 它不会在镜像内生成 multi-user.target.wants 链接——自证因此失败。直接建链接可靠。
	mkdir -p "${SDCARD}/etc/systemd/system/multi-user.target.wants"
	for s in roceos.service roceos-ai.service roceos-vision.service; do
		ln -sf "/etc/systemd/system/${s}" "${SDCARD}/etc/systemd/system/multi-user.target.wants/${s}"
	done

	# ── 防"更新流程删固件"：apt 禁止清单 + 同名空壳包 ──────────────
	# T68M 线实机定位（2026-10）：roceos 的"系统更新/安装依赖"会去装发行版固件包，
	# 而 armbian-firmware 的 control 里 Provides 且 Conflicts 了其中一部分 ——
	# apt 为满足冲突会把 armbian-firmware 整个卸载，连带删掉它管理的固件文件。
	mkdir -p "${SDCARD}/etc/apt/preferences.d" "${SDCARD}/tmp"
	cat >"${SDCARD}/etc/apt/preferences.d/10-inextos-firmware-conflict" <<-'EOF'
	# 与 armbian-firmware 互斥（armbian-firmware 已 Provides 其全部内容）。
	# 若被安装，apt 会为满足冲突而卸载 armbian-firmware，连带删除网卡/WiFi 固件。
	Package: linux-firmware firmware-brcm80211 firmware-ralink firmware-samsung firmware-realtek armbian-firmware-full
	Pin: version *
	Pin-Priority: -1
	EOF

	local name ver sdir
	for name in firmware-atheros firmware-ath9k-htc firmware-carl9170 firmware-iwlwifi \
		firmware-libertas firmware-mediatek firmware-misc-nonfree firmware-sof-signed \
		firmware-ti-connectivity; do
		case "$name" in
			firmware-ath9k-htc) ver="1.4.0-110-ge888634+dfsg1-0.1" ;;
			firmware-carl9170)  ver="1.9.9-450-gad1c721+dfsg-0.1" ;;
			firmware-sof-signed) ver="2025.01-1" ;;
			*)                   ver="20250410-2" ;;
		esac
		sdir="$(mktemp -d)/${name}"
		mkdir -p "${sdir}/DEBIAN"
		cat >"${sdir}/DEBIAN/control" <<-EOF
		Package: ${name}
		Version: ${ver}+inextos1
		Architecture: all
		Section: kernel
		Priority: optional
		Maintainer: iNextOS DC_A588 <root@localhost>
		Description: Compatibility stub for ${name}
		 Firmware content is provided by armbian-firmware. This stub only
		 satisfies dependency checks from the vendor update flow so that
		 installing it cannot remove armbian-firmware or its firmware files.
		EOF
		dpkg-deb -b "${sdir}" "${SDCARD}/tmp/stub-${name}.deb" >/dev/null
		chroot_sdcard dpkg -i "/tmp/stub-${name}.deb" >/dev/null 2>&1 || \
			display_alert "firmware stub ${name} install failed (non-fatal)" "$EXTENSION" "warn"
		rm -rf "$(dirname "$sdir")"
	done
	rm -f "${SDCARD}"/tmp/stub-*.deb

	# ── 消掉 ttyFIQ0 报错 ──────────────────────────────────────
	# 框架默认启用了 serial-getty@ttyFIQ0。本板设备树自 2026-11-30 起把
	# fiq-debugger 置为 disabled（内核 CONFIG_FIQ_DEBUGGER=y，节点一旦使能就独占
	# uart2 注册成 ttyFIQ0，使 console=ttyS2 静默失效、内核日志全丢），因此
	# /dev/ttyFIQ0 不会出现；若 preset 仍拉起该 getty，只会反复刷
	# "Timed out waiting for device dev-ttyFIQ0.device"。
	# 建 mask 链接（等价 systemctl mask，不依赖 chroot 里跑 systemd）——
	# 现在它是防御性的：设备树若被误改回 okay，也只是没有 ttyFIQ0 而已。
	ln -sf /dev/null "${SDCARD}/etc/systemd/system/serial-getty@ttyFIQ0.service"

	# ── 阶段内自证 ────────────────────────────────────────────
	local fail=0
	for f in opt/roceos/roceos opt/roceos/www/index.html \
		opt/roceos-ai/server.py opt/roceos-ai/librkllmrt.so \
		etc/systemd/system/roceos.service \
		etc/nginx/sites-available/roceos.conf etc/nginx/ssl/roceos.crt etc/nginx/ssl/roceos.key; do
		[[ -e "${SDCARD}/${f}" ]] || { display_alert "missing ${f}" "$EXTENSION" "err"; fail=1; }
	done
	# 启用链接必须用 -L 判定：链接目标是【镜像内】绝对路径，宿主机上不存在，
	# 用 -e 会跟随链接而误判为缺失。
	for f in roceos.service roceos-ai.service roceos-vision.service; do
		[[ -L "${SDCARD}/etc/systemd/system/multi-user.target.wants/${f}" ]] || \
			{ display_alert "missing wants link ${f}" "$EXTENSION" "err"; fail=1; }
	done
	for f in etc/apt/preferences.d/10-inextos-firmware-conflict; do
		[[ -f "${SDCARD}/${f}" ]] || { display_alert "missing ${f}" "$EXTENSION" "err"; fail=1; }
	done
	grep -q '^Pin-Priority: -1' "${SDCARD}/etc/apt/preferences.d/10-inextos-firmware-conflict" || { display_alert "apt pin priority wrong" "$EXTENSION" "err"; fail=1; }
	grep -q '^Package: firmware-atheros$' "${SDCARD}/var/lib/dpkg/status" || { display_alert "firmware stub firmware-atheros not installed" "$EXTENSION" "err"; fail=1; }
	[[ -L "${SDCARD}/etc/systemd/system/serial-getty@ttyFIQ0.service" ]] || { display_alert "ttyFIQ0 getty not masked" "$EXTENSION" "err"; fail=1; }
	[[ -L "${SDCARD}/etc/nginx/sites-enabled/roceos.conf" ]] || { display_alert "nginx site not enabled" "$EXTENSION" "err"; fail=1; }
	[[ -e "${SDCARD}/etc/nginx/sites-enabled/default" ]] && { display_alert "default site still present" "$EXTENSION" "err"; fail=1; }
	# ── WiFi 固件：bcmdhd 点名的路径必须真实可用（stat -L 跟随软链）──
	#   fw_bcmdhd.bin → fw_bcm43752a2_pcie_ag.bin（固件本体，数百 KB）
	#   nvram.txt     → nvram_AP6275P.txt（真实 NVRAM，数 KB；
	#                    绝不能指向 nvram_ap6275p.txt，那文件本身只有 20 字节，
	#                    内容是字符串 "nvram_AP6275P.txt"，bcmdhd 解析会失败）
	for f in lib/firmware/ap6275p/fw_bcmdhd.bin \
		lib/firmware/ap6275p/nvram.txt \
		lib/firmware/ap6275p/config.txt; do
		[[ -e "${SDCARD}/${f}" ]] || { display_alert "WiFi(bcmdhd) 缺 ${f}" "$EXTENSION" "err"; fail=1; }
	done
	if [[ -e "${SDCARD}/lib/firmware/ap6275p/fw_bcmdhd.bin" ]]; then
		sz=$(stat -Lc %s "${SDCARD}/lib/firmware/ap6275p/fw_bcmdhd.bin" 2>/dev/null || echo 0)
		(( sz > 102400 )) || { display_alert "fw_bcmdhd.bin 仅 ${sz}B（软链目标不是固件本体）" "$EXTENSION" "err"; fail=1; }
	fi
	if [[ -e "${SDCARD}/lib/firmware/ap6275p/nvram.txt" ]]; then
		sz=$(stat -Lc %s "${SDCARD}/lib/firmware/ap6275p/nvram.txt" 2>/dev/null || echo 0)
		(( sz > 1024 )) || { display_alert "nvram.txt 仅 ${sz}B（指向了转发占位文件）" "$EXTENSION" "err"; fail=1; }
	fi
	[[ $fail == 0 ]] || exit_with_error "a588 roceos customization self-check failed"

	display_alert "roceos web UI installed and enabled (DC_A588)" "$EXTENSION" "info"
	return 0
}

# ══════════════════════════════════════════════════════════════════════════
# 晚钩子：框架在 post_post_debootstrap_tweaks 之后还会做"启用串口控制台"等收尾动作，
# 会把 serial-getty@ttyFIQ0 重新启用。因此在 rootfs 仍挂载、框架收尾之后的
# pre_umount_final_image 再施加一次屏蔽（T68M 线同款，已验证链接可留存到最终镜像）。
# ══════════════════════════════════════════════════════════════════════════
function pre_umount_final_image__a588_roceos() {
	display_alert "Final-pass: masking ttyFIQ0 getty (DC_A588)" "$EXTENSION" "info"

	# 只建立 mask，指向 /dev/null；框架建的 getty.target.wants 链接不动 ——
	# mask 的存在即足以让该 getty 无法启动（systemd 对 masked 单元拒绝启动）。
	mkdir -p "${SDCARD}/etc/systemd/system"
	ln -sf /dev/null "${SDCARD}/etc/systemd/system/serial-getty@ttyFIQ0.service"

	# 最终态断言：mask 必须是符号链接且指向 /dev/null
	[[ -L "${SDCARD}/etc/systemd/system/serial-getty@ttyFIQ0.service" ]] || \
		exit_with_error "ttyFIQ0 mask missing after final pass"
	[[ "$(readlink "${SDCARD}/etc/systemd/system/serial-getty@ttyFIQ0.service")" == "/dev/null" ]] || \
		exit_with_error "ttyFIQ0 mask does not point to /dev/null"
	return 0
}
