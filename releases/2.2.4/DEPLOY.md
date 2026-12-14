# TGEEK MosDNS 2.2.4 新机部署

先在备用 OpenWrt 实机验收。安装包可从 GitHub Release 下载，也可复制到多台设备部署。

## 修复已部署 RC3 的缺失标记

先完整校验压缩包和 SHA256SUMS。在解包目录检查：

```sh
python3 repair-whitelist.py --check
```

看到“可以精确恢复托管标记”后，单独执行：

```sh
python3 repair-whitelist.py
```

修复使用现存 /var/etc/tgeek-mosdns-trusted.txt 和当前自定义规则重建高优先级条目，并把旧白名单备份到 /root。它可以在 MosDNS 停止时运行，全程保留 dnsmasq 和 MosDNS 当前端口以及运行状态。如果提示无法精确对应、有未分类条目或标记残缺，请保留现有文件并核对备份。原版新机不需要运行这个修复入口。

设备若已经由 dnsmasq 兜底，确认 MosDNS 和 dnsmasq 的配置端口与实际监听归属后，再执行相应的服务恢复或 DNS 端口交接。MosDNS 健康运行后才执行正常的 2.2.4 安装预检。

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
pkg=TGEEK-MosDNS-2.2.4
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
