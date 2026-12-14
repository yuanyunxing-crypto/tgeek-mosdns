# TGEEK MosDNS 2.2.4-r3-rc3 新机部署

RC 候选版。先在备用 OpenWrt 实机验收。当前交付为本地压缩包，可复制到多台设备部署。

## 1. 准备新机

先安装并验证该固件对应的 sbwml MosDNS v5 和 LuCI MosDNS。启用内置预设，让 MosDNS 生成 /var/etc/mosdns.json。RC3 是扩展补丁，依赖已经正常运行的原版服务。准备 Python 3、sha256sum、uci、jsonfilter、netstat、nslookup、ubus 和 curl 或 wget。启用 Nikki 时还需要 Mike Farah yq v4。通过 LAN IP 登录 SSH，并在 LuCI 导出整机配置备份。

先选定并验证现有的 DNS 接入方式。新机可用 A 模式，dnsmasq 监听 53，并将普通上游唯一指向 MosDNS 5335。B 模式由 MosDNS 独占 53，dnsmasq 的 DNS 端口为 0，仍负责 DHCP。安装入口仅检查已有端口结构。模式迁移命令及前提见 README.md。

## 2. 校验和预检

把 tar.gz 和对应 .sha256 文件复制到同一新建目录。在该目录用 root SSH 执行：

```sh
pkg=TGEEK-MosDNS-2.2.4-r3-rc3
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
