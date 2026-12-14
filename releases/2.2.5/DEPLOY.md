# TGEEK MosDNS 2.2.5 部署

先在备用 OpenWrt 实机验收。安装包可从 GitHub Release 下载，也可复制到多台设备部署。

## 从旧补丁升级

先确认 MosDNS 已运行且客户端 DNS 正常。运行 `sh setup.sh preflight` 时，安装器会只读核对现有托管标记；如果能根据留存可信列表精确重建，会明确提示可修复。随后执行 `sh setup.sh`，安装器会自动备份并恢复必要的标记，再安装、按需重启并验证服务。正常升级无需单独运行 Python 或手动重启。

全新原版机器仍由安装入口创建托管区块。现有标记残缺、重复，或无法精确重建时，安装提前停止。已安全恢复的区块作为随后核心安装和回退的基础，原白名单另有备份。

仅当 MosDNS 已经停止、需要先准备故障恢复时，才单独使用 `python3 repair-whitelist.py --check` 和 `python3 repair-whitelist.py`。该工具不会切换端口或启动服务；先保留可用的 DNS 兜底，再核对端口归属。

## 1. 准备新机

先安装并验证该固件对应的 sbwml MosDNS v5 和 LuCI MosDNS。启用内置预设，让 MosDNS 生成 /var/etc/mosdns.json。本包是扩展补丁，依赖已经正常运行的原版服务。准备 Python 3、sha256sum、uci、jsonfilter、netstat、nslookup、ubus 和 curl 或 wget。启用 Nikki 时还需要 Mike Farah yq v4。通过 LAN IP 登录 SSH，并在 LuCI 导出整机配置备份。

先选定并验证现有的 DNS 接入方式。新机可用 A 模式，dnsmasq 监听 53，并将普通上游唯一指向 MosDNS 5335。B 模式由 MosDNS 独占 53，dnsmasq 的 DNS 端口为 0，仍负责 DHCP。也可使用非标准端口，例如 MosDNS 15453、dnsmasq 15353。安装入口验收已有端口、监听归属和解析，并保留原配置。DHCP 下发的 DNS 地址不携带端口，若客户端走现有标准 53 转发入口，部署时应保留该入口。模式迁移命令及前提见 README.md。

## 端口互换后验收

例如从 MosDNS 53、dnsmasq 15353 切到 MosDNS 15353、dnsmasq 53。
先用设备自己的管理流程完成端口交接，并同步所有指向旧端口的上游和客户端入口。
如果 dnsmasq 转发到 MosDNS，请更新到 MosDNS 的新地址及端口。
两个服务都运行后，执行：

```sh
/usr/bin/tgeek-mosdns-ports status
/usr/bin/tgeek-mosdns custom-local-preflight
/usr/bin/tgeek-mosdns custom-local-verify
```

验收通过后再保存自定义域名。补丁每次读取当前端口，保存时不改两个服务的端口或上游。
显式 A/B/C 迁移和 DNS Guard 保留各自的约束。

## 2. 校验和预检

把 tar.gz 和对应 .sha256 文件复制到同一新建目录。在该目录用 root SSH 执行：

```sh
pkg=TGEEK-MosDNS-2.2.5
sha256sum -c "$pkg.tar.gz.sha256" &&
tar -xzf "$pkg.tar.gz" &&
cd "$pkg" &&
sha256sum -c SHA256SUMS &&
sh setup.sh preflight
```

检查识别出的 A/B/C 模式、监听归属和 LuCI 兼容结果。退出码非零时停止。预检可在 /tmp 中生成临时检查文件，持久配置和服务状态保持原样。

## 3. 安装

预检通过后，在同一解包目录单独执行：

```sh
sh setup.sh
```

安装需要联网获取规则，会备份相关文件并重启 MosDNS。首次安装会启用 TGEEK Apple 优化。DNS 事务期间 LAN 解析可能短暂中断。RC2 升级和新装走同一入口，保留可识别的原有用户规则。

## 4. 验收

```sh
/usr/bin/tgeek-mosdns custom-local-preflight
/usr/bin/tgeek-mosdns custom-local-verify
/usr/bin/tgeek-mosdns custom-local status
```

在现有 MosDNS Rules 页面添加一条确实需要国内优先的域名，保存后重新打开页面确认条目保留。核对 /var/etc/tgeek-mosdns-trusted.txt 中的该条目和 forward_local 链路。用日志或统计确认实际查询命中，随后在备用机验证规则回退、LAN TCP/UDP DNS、IPv6、DHCP 续租和重启。启用 Nikki 时另测 DIRECT、代理连接及实际出站。完整广告报告可单独运行 /usr/bin/tgeek-mosdns verify。

## 5. 回退

- 自定义域名变更：`/usr/bin/tgeek-mosdns custom-local rollback`
- LuCI 页面与 ACL：`python3 /usr/libexec/tgeek-mosdns-luci-integration.py rollback`
- 核心安装或升级：核对最近快照后使用 `/usr/bin/tgeek-mosdns rollback last`。该操作可能恢复 DHCP 和 Nikki 配置，需要通过 LAN SSH 执行。

本包未在全新 OpenWrt 实机安装。实机启动、重启、LAN 验收和完整回退仍须在备用机确认。

## LuCI 运行概览

打开原版 MosDNS → 规则列表。概览显示 LAN 53 上可识别的监听进程、dnsmasq 显式上游、Nikki 生效配置的 DIRECT 服务器、MosDNS 运行文件引用的规则和主流程。点击刷新读取当前状态。客户端实际获得的 DNS、规则在内存中的版本与单次查询命中，需要结合客户端和查询日志确认。概览只读，原有保存与回退仍在自定义国内域名标签。

## 原版 MosDNS 规则页操作

- 广告规则更新：从 AWAvenue、YouTube 或两套规则中选择。先用包内 prepare-ads-rules.sh 准备文件，再在原版 MosDNS 广告规则设置中添加相应文件路径并保存。页面只更新已有本地文件且被运行配置引用的规则。
- Nikki YouTube 广告联动：使用独立的启用和关闭按钮。沿用已有精确匹配规则、版本与 API 检查、回退路径。启停可能重启 Nikki。网页单独更新 MosDNS 广告规则时保留当前 Nikki 设置。
- 国内外分流：保留原本的国内外上游和客户端 DNS 入口。在自定义国内域名标签里按需加入确切的注册域名。手工普通白名单仍在原版白名单标签。保留文件里的 TGEEK 托管区块与标记。
- 规则要对终端请求生效，客户端 DNS 链路须经过 MosDNS。dnsmasq 为主入口时，可按已有配置转发给 MosDNS，补丁保留端口和上游。

## 手工白名单

原版 MosDNS → 规则列表 → 白名单只显示手工条目。保存或清空手工内容时，后台保留当前 TGEEK 托管区块。已缺少标记的设备先运行本包的 repair-whitelist.py --check，验证可精确恢复后再修复。广告更新和 Nikki 联动保留原有的单独确认操作。
