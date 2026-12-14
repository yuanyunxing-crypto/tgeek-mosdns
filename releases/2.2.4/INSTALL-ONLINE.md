# TGEEK MosDNS 2.2.4 在线安装

适用于已在 OpenWrt 正常运行的 sbwml MosDNS v5。依赖、RC3 白名单托管标记恢复与端口互换见[部署指南](DEPLOY.md)。全新设备的完整实机安装、重启和回退仍待验收。

## 下载、校验与只读预检

```sh
pkg=TGEEK-MosDNS-2.2.4
base='https://github.com/yuanyunxing-crypto/tgeek-mosdns/releases/download/v2.2.4'
workdir="$(mktemp -d /tmp/tgeek-mosdns-224.XXXXXX)" &&
cd "$workdir" &&
wget -O "$pkg.tar.gz" "$base/$pkg.tar.gz" &&
wget -O "$pkg.tar.gz.sha256" "$base/$pkg.tar.gz.sha256" &&
sha256sum -c "$pkg.tar.gz.sha256" &&
tar -xzf "$pkg.tar.gz" &&
cd "$pkg" &&
sha256sum -c SHA256SUMS &&
sh setup.sh preflight
```

RC3 若缺少白名单托管标记，先按[部署指南](DEPLOY.md)运行 `python3 repair-whitelist.py --check`。检查提示可精确恢复时，再执行修复。修复脚本不重启服务。

预检通过后先备份设备配置，并在同一个 SSH 会话单独安装：

```sh
cd "$workdir/$pkg" && sh setup.sh
```

安装后运行 `/usr/bin/tgeek-mosdns custom-local-preflight` 和 `/usr/bin/tgeek-mosdns custom-local-verify`。在备用机验证 LuCI 保存、LAN DNS、重启和回退。规则、LuCI 与核心升级的回退入口见[部署指南](DEPLOY.md)。
