# gh-mirror-get

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/xianjinas/gh-mirror-get/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/python-3.8%2B-blue.svg)](https://www.python.org)
[![tests](https://github.com/xianjinas/gh-mirror-get/actions/workflows/tests.yml/badge.svg)](https://github.com/xianjinas/gh-mirror-get/actions/workflows/tests.yml)

> 一条命令，把 GitHub Release 资产走「当前最快的镜像」下载下来，并做 SHA256 校验。
> A tiny CLI that downloads GitHub release assets through the fastest mirror, with SHA256 verification.

国内直连 `github.com` 经常不稳、甚至不通，但很多镜像站能用。`gh-mirror-get` 会：

1. 自动探测多个镜像，挑当前最快的；
2. 从 GitHub Release 拉取资产（API 直连失败会自动走镜像回退）；
3. 支持断点续传；
4. 下载完用 Release 元数据里的官方 `digest` 做 SHA256 校验。

## 安装

```bash
pip install .
# 或开发模式
pip install -e .
```

零第三方依赖，Python 3.8+。

## 用法

列出某个仓库最新 Release 的资产：

```bash
gh-mirror-get cli/cli --list
```

下载匹配的资产（自动选最快镜像 + 校验）：

```bash
gh-mirror-get cli/cli --asset "*win64*.zip" -o ./downloads
```

指定 tag：

```bash
gh-mirror-get BurntSushi/ripgrep --tag 14.1.0 --asset "*x86_64-pc-windows*.zip"
```

用镜像直接下载任意 GitHub 文件 URL：

```bash
gh-mirror-get --url https://github.com/jqlang/jq/releases/download/jq-1.7.1/jq-windows-amd64.exe -o .
```

没有安装脚本入口时，也可用模块方式：

```bash
python -m gh_mirror_get cli/cli --list
```

## 镜像

内置：直连、`gh-proxy.com`、`ghfast.top`、`ghproxy.net`。

- `--mirror <prefix>` 追加自定义镜像（可重复）；
- `--direct-only` 只用直连，不走镜像。

## 校验

Release 资产的 `digest` 形如 `sha256:abcd...`。下载后本地计算 SHA256 比对，不一致会直接报错，不会落成正式文件（保留 `.part` 便于排查）。`--no-verify` 可跳过校验。

## 断点续传

下载写入 `<名>.part`，中断后重跑会从断点继续（服务器支持 `Range` 时）。

## 开发

```bash
python -m unittest discover -s tests -v
```

## 许可

MIT
