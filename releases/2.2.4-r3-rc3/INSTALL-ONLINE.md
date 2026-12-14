# TGEEK MosDNS 2.2.4-r3-rc3 在线部署

**RC 候选版，待 OpenWrt 实机验收。** 新设备先安装并验证原版 sbwml MosDNS v5、LuCI MosDNS 和依赖，确认现有 DNS 正常运行。适用范围、依赖和端口模式见[部署清单](DEPLOY.md)。

## 下载、校验和只读预检

在 OpenWrt 上通过 LAN IP 登录 root SSH。

```sh
pkg=TGEEK-MosDNS-2.2.4-r3-rc3
base='https://raw.githubusercontent.com/yuanyunxing-crypto/tgeek-mosdns/refs/heads/release/2.2.4-r3-rc3/releases/2.2.4-r3-rc3'
workdir="$(mktemp -d /tmp/tgeek-mosdns-rc3.XXXXXX)" &&
cd "$workdir" &&
wget -O "$pkg.tar.gz" "$base/$pkg.tar.gz" &&
wget -O "$pkg.tar.gz.sha256" "$base/$pkg.tar.gz.sha256" &&
sha256sum -c "$pkg.tar.gz.sha256" &&
tar -xzf "$pkg.tar.gz" &&
cd "$pkg" &&
sha256sum -c SHA256SUMS &&
sh setup.sh preflight
```

预检通过后，先通过 LuCI 导出整机配置备份，再在同一个 SSH 会话单独执行：

```sh
cd "$workdir/$pkg" && sh setup.sh
```

## 验收与回退

```sh
/usr/bin/tgeek-mosdns custom-local-preflight
/usr/bin/tgeek-mosdns custom-local-verify
/usr/bin/tgeek-mosdns custom-local status
```

在备用机验证 LuCI 保存及恢复、规则命中、LAN TCP/UDP 与 IPv6 DNS、DHCP 续租和重启。仅回退自定义域名用 `/usr/bin/tgeek-mosdns custom-local rollback`。LuCI 页面和核心安装的回退命令及范围见[部署清单](DEPLOY.md)。
