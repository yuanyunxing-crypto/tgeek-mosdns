# TGEEK MosDNS 2.2.5 在线安装

先确认设备已安装且正常运行 sbwml MosDNS v5。依赖、端口、故障恢复和回退见[部署说明](DEPLOY.md)。全新 OpenWrt 实机安装和回退仍待验收。

## 下载和只读预检

```sh
pkg=TGEEK-MosDNS-2.2.5
base='https://github.com/yuanyunxing-crypto/tgeek-mosdns/releases/download/v2.2.5'
workdir="$(mktemp -d /tmp/tgeek-mosdns-225.XXXXXX)" &&
cd "$workdir" &&
wget -O "$pkg.tar.gz" "$base/$pkg.tar.gz" &&
wget -O "$pkg.tar.gz.sha256" "$base/$pkg.tar.gz.sha256" &&
sha256sum -c "$pkg.tar.gz.sha256" &&
tar -xzf "$pkg.tar.gz" &&
cd "$pkg" &&
sha256sum -c SHA256SUMS &&
sh setup.sh preflight
```

预检通过后，在同一 SSH 会话单独执行 `sh setup.sh`。安装会自动备份并恢复可精确重建的旧白名单标记，再继续升级和服务验收。正常升级无需另跑 Python 或手动重启。若 MosDNS 已经停止，请先按部署说明恢复。

## 验收和回退

打开原版 MosDNS → 规则列表，查看 DNS 运行概览、广告规则更新、Nikki 联动和自定义国内域名。先在备用机验证保存、重启、LAN DNS 和回退。核心、LuCI 和自定义规则各自的回退入口见[部署说明](DEPLOY.md)。
