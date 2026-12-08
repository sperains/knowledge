# Windows 家庭相册与影视库部署手册

整理日期：2026-12-08。状态：部署方案已选定，配置与操作步骤待实机验收。

本文将本次对话中选定的方案整理为可在家用电脑重复执行的部署手册：使用 Windows、Docker Desktop 和 WSL2 分别运行 Immich 与 Jellyfin，手机通过局域网或 Tailscale 访问。Jellyfin 的 NVIDIA 硬件转码单独启用和验证。

## 1. 已确认条件与实施状态

| 项目 | 本次已确认的信息 |
| --- | --- |
| 部署设备 | 家里已有台式机，无 NAS；选择 Docker Desktop + WSL2 部署 |
| 家用显卡 | NVIDIA RTX 4060 Ti，来自用户说明 |
| 家用存储 | 约 300GB 空闲，具体分区及物理磁盘位置待核对 |
| CPU 与内存 | 用户说明与公司电脑相同，但本次未成功读取具体型号和容量，不作性能保证 |
| 公司电脑环境 | 用户提供的输出确认 Docker Desktop 4.99.0、Docker Engine 29.9.3、Docker Compose v5.7.0 可用 |
| 服务运行状态 | 尚无 Immich、Jellyfin 启动成功及手机访问的实测结果 |
| GPU、外网及恢复测试 | 均待验证；本文命令不代表这些操作已经执行 |

公司电脑上的版本仅作为本次对话证据，不要求家里安装完全相同的 Docker 版本。需要复刻应用版本时，保留部署后生成的配置文件和版本记录。

本文用于全新部署。若已执行过对话中的 `~/home-media-trial` 试装脚本，或 Docker 中已有其他 Immich 实例，先核对现有容器、端口、目录和数据；官方 Immich 配置可能包含固定容器名，不应直接假定两套实例可以并行运行。

## 2. 服务、目录与终端约定

| 服务 | 职责 | Windows 本机地址 | 手机客户端 |
| --- | --- | --- | --- |
| Immich | 手机照片、视频备份与浏览 | `http://localhost:2283` | Immich |
| Jellyfin | 电影、电视剧管理与播放 | `http://localhost:8096` | Jellyfin |
| Tailscale，可选 | 在外面访问家里的两个服务 | 使用电脑的 Tailscale 地址 | Tailscale |

影视文件自行准备，Jellyfin 负责整理与播放。本手册使用两份独立 Compose 项目，Immich 包含数据库等配套容器。

目录约定：

```text
~/home-media/
├── jellyfin/
│   ├── compose.yaml
│   ├── compose.nvidia.yaml
│   ├── .env
│   └── media/
│       ├── movies/
│       └── tv/
├── immich/
│   ├── docker-compose.yml
│   ├── compose.windows.yaml
│   ├── .env
│   └── library/
└── VERSIONS.txt
```

- `~` 指家里 WSL 用户的主目录，无需与公司电脑使用相同用户名。
- `powershell` 代码块在 Windows PowerShell 执行；管理员权限会单独标明。
- `bash` 代码块在 WSL Ubuntu 执行，不要直接粘贴到 PowerShell。
- Immich 原文件保存在 `immich/library`；Jellyfin 媒体保存在 `jellyfin/media`。
- Immich 数据库、Jellyfin 配置和缓存使用 Docker 命名卷，不位于上述目录树中。

## 3. 为什么这次仍选择 Docker

Windows 原生安装的 Jellyfin 访问显卡和本机文件更直接，排障涉及的环节较少。用户在了解限制后，明确选择先用 Docker。

Jellyfin 的[容器安装页](https://jellyfin.org/docs/general/installation/container/)仍建议 Windows 用户原生安装，并声明该平台的容器部署不在其支持范围；但其 [NVIDIA 专页](https://jellyfin.org/docs/general/post-install/transcoding/hardware-acceleration/nvidia/)又说明 Windows 驱动可向 WSL2 和 Docker 提供 NVENC/NVDEC、CUDA 访问。两处口径存在差异，因此记录为有可行路径、需要实测，不写成“Docker 不能硬件转码”或“所有功能均获官方支持”。

实际需注意：

- GPU 访问经过 Windows 驱动、WSL2、Docker 和容器内 FFmpeg，必须实际验证编解码。
- Windows 文件系统挂载到 Linux 容器后，文件变更通知和访问性能存在差异；新增影视可通过定时或手动扫描发现。
- 手机手动填写服务器地址只需正常发布端口；自动发现和 DLNA 涉及更多网络行为，本手册不作为这两项能力的验证记录。
- Docker Desktop 必须运行；容器重启策略不能代替 Docker Desktop 自身启动。

本手册首先验证网页、手机 App 和实际播放，再启用硬件转码。

## 4. 安装与检查基础环境

### 4.1 安装 WSL2

如果家里已经安装 Ubuntu 和 WSL2，可直接检查，不重复安装。

尚未安装时，在 Windows 管理员 PowerShell 执行：

```powershell
wsl --install -d Ubuntu
```

按提示重启，打开 Ubuntu 并创建 Linux 用户。随后在 Windows PowerShell 检查：

```powershell
wsl --update
wsl --version
wsl -l -v
```

确认 Ubuntu 对应的 `VERSION` 为 `2`。实际发行版名称不同，后续涉及发行版名称的操作按真实名称替换。

### 4.2 安装 Docker Desktop

从 [Docker Desktop Windows 安装页](https://docs.docker.com/desktop/setup/install/windows-install/)下载，安装并启动后确认：

1. 使用 WSL2 后端。
2. 使用 Linux containers。
3. 在 `Settings → Resources → WSL Integration` 启用 Ubuntu 集成。

采用 Docker Desktop 的 WSL 集成即可，无需再在 Ubuntu 内安装另一套 Docker Engine，避免两套运行环境混淆。参见 [Docker WSL2 说明](https://docs.docker.com/desktop/features/wsl/)。

### 4.3 检查资源和磁盘位置

在 WSL Ubuntu 执行：

```bash
docker version
docker compose version
docker info
free -h
df -h "$HOME"
```

应能同时看到 Docker Client 和 Server，Compose 正常返回版本，`docker info` 没有连接服务失败的错误。

按照本次整理时的 [Immich 要求](https://docs.immich.app/install/requirements/)，内存最低 6GB、推荐 8GB，CPU 最低 2 核、推荐 4 核。两套服务与 Windows 同时运行，整机至少 16GB 是本手册的部署建议，不是两套软件共同公布的硬性要求；还需检查 WSL 是否被限制了可用内存。

300GB 空闲空间必须在实际承载数据的分区上：

- WSL 主目录使用 Ubuntu 虚拟磁盘所在的 Windows 分区。
- Docker 命名卷使用 Docker Desktop 数据磁盘所在的分区。
- D 盘有空闲，不代表默认位于 C 盘的 WSL 或 Docker 会自动使用它。

磁盘较紧张时，先确定 WSL 与 Docker 数据位置，再大量上传。WSL 环境迁移参见 [[../WSL/WSL备份与迁移操作指南|WSL 备份与迁移操作指南]]；其中 Ubuntu 导出不包含 Docker Desktop 独立管理的数据，仍需分别备份。

## 5. 生成完整部署配置

以下脚本在 WSL Ubuntu 中整段执行。它创建配置、下载镜像并检查 Compose 语法，尚不启动两个服务。

首次获取 Jellyfin 稳定镜像后，将 `.env` 固定为实际镜像摘要；Immich 先解析一个稳定发行版本，再下载该版本对应的官方 Compose 与环境文件。再次在另一台电脑运行初始化脚本，会选择执行当天的稳定版本；严格复刻已部署版本应复制已生成的配置文件。

Immich 官方提供 [Compose 安装流程](https://docs.immich.app/install/docker-compose/)。Windows 下数据库不能直接放在 `/mnt/c`、`/mnt/d` 等 NTFS 挂载目录，本脚本采用官方要求允许的 Docker 命名卷，参见 [Windows 数据库存储要求](https://docs.immich.app/install/requirements/)。

```bash
bash <<'SETUP'
set -euo pipefail
umask 077

media_root="$HOME/home-media"

for dependency in docker curl sed head od tr; do
  command -v "$dependency" >/dev/null || {
    echo "缺少命令：$dependency"
    exit 1
  }
done

docker info >/dev/null
docker compose version

if [ -e "$media_root" ]; then
  echo "目录已经存在，停止以避免覆盖：$media_root"
  exit 1
fi

mkdir -p "$media_root/jellyfin/media/movies"
mkdir -p "$media_root/jellyfin/media/tv"
mkdir -p "$media_root/immich"

# 首次选择稳定镜像，随后固定摘要。
docker pull jellyfin/jellyfin:latest

jellyfin_image="$(
  docker image inspect jellyfin/jellyfin:latest \
    --format '{{index .RepoDigests 0}}'
)"

case "$jellyfin_image" in
  *@sha256:*) ;;
  *)
    echo "无法获取 Jellyfin 镜像摘要，停止。"
    exit 1
    ;;
esac

cat > "$media_root/jellyfin/.env" <<ENV
JELLYFIN_IMAGE=$jellyfin_image
MEDIA_LOCATION=./media
COMPOSE_FILE=compose.yaml
COMPOSE_PATH_SEPARATOR=:
ENV

cat > "$media_root/jellyfin/compose.yaml" <<'YAML'
name: home-jellyfin

services:
  jellyfin:
    image: ${JELLYFIN_IMAGE:?请配置 JELLYFIN_IMAGE}
    restart: unless-stopped
    environment:
      TZ: Asia/Shanghai
    ports:
      - "8096:8096/tcp"
    volumes:
      - config:/config
      - cache:/cache
      - ${MEDIA_LOCATION:-./media}:/media:ro

volumes:
  config:
    name: home-jellyfin-config
  cache:
    name: home-jellyfin-cache
YAML

cat > "$media_root/jellyfin/compose.nvidia.yaml" <<'YAML'
services:
  jellyfin:
    environment:
      NVIDIA_VISIBLE_DEVICES: all
      NVIDIA_DRIVER_CAPABILITIES: compute,video,utility
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: all
              capabilities: [gpu]
YAML

# 先确定具体版本，再下载同一版本配套文件。
immich_release_url="$(
  curl -fsSL --retry 3 -o /dev/null \
    -w '%{url_effective}' \
    https://github.com/immich-app/immich/releases/latest
)"
immich_version="${immich_release_url##*/}"

if [[ ! "$immich_version" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  echo "无法识别 Immich 稳定版本：$immich_version"
  exit 1
fi

cd "$media_root/immich"

curl -fL --retry 3 \
  "https://github.com/immich-app/immich/releases/download/$immich_version/docker-compose.yml" \
  -o docker-compose.yml

curl -fL --retry 3 \
  "https://github.com/immich-app/immich/releases/download/$immich_version/example.env" \
  -o .env

database_password="$(
  head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \n'
)"

sed -i \
  -e 's|^UPLOAD_LOCATION=.*|UPLOAD_LOCATION=./library|' \
  -e 's|^DB_DATA_LOCATION=.*|DB_DATA_LOCATION=pgdata|' \
  -e "s|^IMMICH_VERSION=.*|IMMICH_VERSION=$immich_version|" \
  -e "s|^DB_PASSWORD=.*|DB_PASSWORD=$database_password|" \
  .env

unset database_password

cat >> .env <<'ENV'

TZ=Asia/Shanghai
COMPOSE_FILE=docker-compose.yml:compose.windows.yaml
COMPOSE_PATH_SEPARATOR=:
ENV

cat > compose.windows.yaml <<'YAML'
name: home-immich

volumes:
  pgdata:
    name: home-immich-pgdata
YAML

cd "$media_root/jellyfin"
docker compose config --quiet

cd "$media_root/immich"
docker compose config --quiet

{
  date -Is
  printf 'Immich version: %s\n' "$immich_version"
  printf 'Jellyfin image: %s\n' "$jellyfin_image"
  docker version --format 'Docker Engine: {{.Server.Version}}'
  docker compose version
} > "$media_root/VERSIONS.txt"

echo
echo "配置检查完成。"
echo "部署目录：$media_root"
echo "版本记录：$media_root/VERSIONS.txt"
echo "下一步：分别启动两套服务。"
SETUP
```

`.env` 包含随机生成的数据库密码，应作为私人配置保存。初始化中途失败时保留已生成文件和错误输出；脚本不会覆盖已有目录，不要通过删除不明数据来强行重跑。先定位失败步骤，再从对应步骤继续。

## 6. 启动和首次设置

### 6.1 启动 Jellyfin

在 WSL 执行：

```bash
cd ~/home-media/jellyfin
docker compose pull
docker compose up -d
docker compose ps
```

在 Windows 浏览器打开 `http://localhost:8096`，创建管理员账户，然后添加媒体库：

| 媒体类型 | 容器内目录 |
| --- | --- |
| 电影 | `/media/movies` |
| 电视剧 | `/media/tv` |

路径填写容器内部路径，不填写 Windows 路径或 WSL 的 `~/home-media`。

### 6.2 启动 Immich

```bash
cd ~/home-media/immich
docker compose pull
docker compose up -d
docker compose ps
```

首次需要下载镜像并初始化数据库，等待服务启动后，在 Windows 浏览器打开 `http://localhost:2283`，创建管理员账户并上传几张测试照片。

两套服务分别创建账户。Immich 的数据库密码用于服务内部连接，不是网页登录密码。

打不开页面时，在对应服务目录检查：

```bash
docker compose ps
docker compose logs --tail=100
```

## 7. 导入影视与照片

推荐媒体命名：

```text
media/
├── movies/
│   └── 电影名称 (年份)/
│       ├── 电影名称 (年份).mkv
│       └── 电影名称 (年份).zh.srt
└── tv/
    └── 电视剧名称 (年份)/
        └── Season 01/
            ├── 电视剧名称 S01E01.mkv
            └── 电视剧名称 S01E02.mkv
```

在 WSL 打开 Windows 文件管理器：

```bash
cd ~/home-media/jellyfin/media
explorer.exe .
```

将影片放入相应子目录，再在 Jellyfin 后台扫描媒体库。当前媒体挂载为只读，源文件从 Windows 文件管理器或 WSL 管理。

Immich 通过网页或手机 App 上传。不要直接往 `immich/library` 的内部目录复制文件，也不要手动移动已经上传的照片。需要索引已有文件夹时，单独配置官方“外部图库”功能。

如果媒体实际位于 Windows D 盘，可先创建目标目录，再把 Jellyfin `.env` 中的 `MEDIA_LOCATION` 改为相应 WSL 路径，例如 `/mnt/d/HomeMedia/media`，随后执行 `docker compose up -d`。已有文件需要自行移动到新目录，本操作不会自动迁移文件。

Windows 挂载目录的变更通知和访问性能与 Linux 文件系统有差异，保留定时或手动扫描方式，参见 [Docker WSL 文件系统建议](https://docs.docker.com/desktop/features/wsl/best-practices/)。

## 8. 启用和验证 NVIDIA 硬件转码

先通过基础播放测试，再进行本节操作。Windows 安装支持 WSL2 的 NVIDIA 驱动，Docker Desktop 使用 WSL2 后端，参见 [Docker GPU 要求](https://docs.docker.com/desktop/features/gpu/)。

在 Windows PowerShell 检查：

```powershell
nvidia-smi
wsl --update
```

在 WSL 检查：

```bash
nvidia-smi
```

WSL 中未找到命令时，可检查 `/usr/lib/wsl/lib/nvidia-smi` 是否存在；不要据此直接认定显卡不可用，也不要直接套用 Linux 物理主机安装内核显卡驱动的步骤。

启用已生成的 GPU 配置：

```bash
cd ~/home-media/jellyfin

sed -i \
  's|^COMPOSE_FILE=.*|COMPOSE_FILE=compose.yaml:compose.nvidia.yaml|' \
  .env

docker compose config --quiet
docker compose up -d
docker compose exec jellyfin nvidia-smi
```

`.env` 记录了两个 Compose 文件，因此以后在该目录正常执行 `docker compose up -d` 也会加载 GPU 配置。该配置只给 Jellyfin 分配 GPU，尚未给 Immich 配置 GPU 加速。

Jellyfin 后台播放／转码设置：

1. 硬件加速选择 NVIDIA NVENC。
2. 启用硬件编码。
3. 按显卡支持情况选择解码选项，不直接全选。
4. 先使用普通 H.264 或 HEVC 测试影片。

依据：[Jellyfin NVIDIA 配置与验证](https://jellyfin.org/docs/general/post-install/transcoding/hardware-acceleration/nvidia/)。

实际验收：

1. 播放测试影片，主动降低分辨率或码率，例如将 1080p 切为 720p。
2. 确认发生视频转码，而不只是音频转码、封装转换或原文件直接播放。
3. 查看 Jellyfin 播放信息与 FFmpeg 日志，确认输出使用 `h264_nvenc` 等 NVIDIA 编码器，并且播放成功。
4. Windows 任务管理器中的 GPU Video Encode 活动可作为辅助证据。

`nvidia-smi` 成功只证明一部分 GPU 访问链路；直接播放时没有编码活动也是正常情况。这两者均不能单独代替转码验收。

启用后失败，可退回基础配置：

```bash
cd ~/home-media/jellyfin

sed -i \
  's|^COMPOSE_FILE=.*|COMPOSE_FILE=compose.yaml|' \
  .env

docker compose up -d
```

同时在 Jellyfin 后台关闭硬件加速，再检查驱动、容器和 FFmpeg 日志。

## 9. 手机局域网访问

手机与电脑需要连接互通的同一局域网。电脑可插网线、手机连 Wi-Fi；访客 Wi-Fi 或公司网络可能隔离设备。

在 Windows PowerShell 执行：

```powershell
ipconfig
```

查找正在使用的以太网或无线网卡的 IPv4 地址。假设为 `192.168.1.100`：

| 客户端 | 服务器地址 |
| --- | --- |
| Jellyfin | `http://192.168.1.100:8096` |
| Immich | `http://192.168.1.100:2283` |

替换为真实 Windows 网卡地址，不使用 Docker 或 WSL 虚拟网卡地址。手机上的 `localhost` 指向手机自身。

先在手机浏览器测试，再安装和连接 App：

- [Jellyfin 官方客户端](https://jellyfin.org/downloads/clients/)：Android、iPhone、iPad 等。
- [Immich 官方客户端](https://immich.app/download)：Android 和 iPhone。

填写对应服务器地址，使用网页端已创建的账户登录。iPhone 若提示访问本地网络，需要允许。家里部署稳定后，可在路由器设置 DHCP 地址保留，避免电脑 IP 改变。

## 10. Windows 防火墙

电脑能打开网页、手机打不开时，先检查 Windows IP、网络隔离与防火墙，不关闭整个防火墙。

在自己家里可信的网络中，将 Windows 当前网络设为专用网络，再在管理员 PowerShell 执行：

```powershell
New-NetFirewallRule `
  -DisplayName "Home Media LAN" `
  -Direction Inbound `
  -Action Allow `
  -Protocol TCP `
  -LocalPort 8096,2283 `
  -Profile Private `
  -RemoteAddress LocalSubnet
```

该规则适用于专用网络的当前局域网访问。公司网络策略与其他网络配置应另行核对，不把它当成全网络通用规则。

Docker Desktop 的端口发布将服务提供给主机及局域网，最终仍受 Windows 防火墙控制，参见 [Docker 网络说明](https://docs.docker.com/desktop/features/networking/)。

## 11. Immich 手机自动备份

1. 登录 Immich，授予所需照片与视频访问权限。
2. 在备份设置中选择相册，先使用小型测试相册。
3. 开始上传，确认服务器端可查看和下载。
4. 验证后再选择完整相册。

Immich 默认只在 Wi-Fi 下上传；后台上传受手机系统调度影响：Android 检查电池优化和后台运行限制，iPhone 开启后台 App 刷新。首次批量上传建议保持 App 在前台。依据：[Immich 手机备份说明](https://docs.immich.app/features/mobile-backup/)。

上传到电脑后仍需独立备份，不将自动上传等同于完整容灾。

## 12. 使用 Tailscale 外网访问

先验证局域网，再在家里 Windows 电脑和手机上安装 Tailscale，两端加入同一私人网络并保持连接。此方案不要求将 Tailscale 再运行在容器中。

假设家里电脑的 Tailscale IP 为 `100.80.90.100`：

```text
Jellyfin：http://100.80.90.100:8096
Immich：http://100.80.90.100:2283
```

使用真实 Tailscale 地址。关闭手机 Wi-Fi，切换移动网络并验证两个服务。

如果局域网正常、Tailscale 不通，检查设备在线状态、访问策略、Windows 防火墙和 Jellyfin 远程访问设置。第 10 节的 `LocalSubnet` 规则不能视为已覆盖 Tailscale；需要针对实际连接和防火墙配置另外核验。

参见 [Jellyfin Tailscale 指南](https://jellyfin.org/docs/general/post-install/networking/tailscale/)。远程速度受家庭上行带宽、手机网络以及直连或中继路径影响。

## 13. 日常维护与开机恢复

所有命令在 WSL 的对应服务目录执行：

```bash
cd ~/home-media/jellyfin
```

或：

```bash
cd ~/home-media/immich
```

| 操作 | 命令 |
| --- | --- |
| 创建、启动或应用配置 | `docker compose up -d` |
| 查看状态 | `docker compose ps` |
| 查看最近日志 | `docker compose logs --tail=100` |
| 跟踪日志 | `docker compose logs -f` |
| 停止，保留容器和数据 | `docker compose stop` |
| 启动已停止容器 | `docker compose start` |

两个项目均通过 `.env` 记录需要加载的配置文件。Compose 命令在 WSL 执行，配置中的路径分隔符也按 Linux 设置。

`restart: unless-stopped` 的前提是 Docker Desktop 已启动；手动停止的容器需要重新启动。电脑关机、休眠或退出 Docker Desktop 后无法访问；锁屏和关闭显示器通常不影响服务运行。

可设置 Docker Desktop 在登录后启动，并在需要服务时保持电脑开机、不自动休眠。重启电脑后实际测试恢复情况，不将“登录后启动”视为无人登录时即可提供服务的保证。

## 14. 容量、备份与恢复

### 14.1 容量安排

300GB 适合起步体验，建议优先保存个人照片和视频，影视先放少量。定期检查实际 Windows 分区的剩余空间，预留镜像、缓存和转码空间。

按照本次整理时的 [Immich 容量说明](https://docs.immich.app/install/requirements/)，缩略图和转码视频平均可能增加约 10%～20% 存储占用；实际大小由照片和视频组成决定。

### 14.2 备份范围

| 内容 | 本文位置 | 处理方式 |
| --- | --- | --- |
| 配置、环境文件、版本记录 | `~/home-media` 中的配置文件 | 保留，环境文件包含凭据 |
| Immich 上传文件、生成文件和数据库备份 | `~/home-media/immich/library` | 复制到独立存储 |
| Immich 在线数据库 | `home-immich-pgdata` 命名卷 | 使用数据库备份或停库一致性备份 |
| Jellyfin 账户、媒体库设置和播放记录 | `home-jellyfin-config` 命名卷 | 需要这些状态时备份 |
| Jellyfin 影视文件 | `~/home-media/jellyfin/media`，或自定义位置 | 按可重新获取程度决定 |
| Jellyfin 缓存 | `home-jellyfin-cache` 命名卷 | 通常可重建 |

只复制 `~/home-media` 不包含命名卷的原始内容；只导出 Ubuntu 也不等于备份 Docker Desktop 命名卷。

### 14.3 Immich 备份流程

按照 [Immich 备份与恢复说明](https://docs.immich.app/administration/backup-and-restore/)，数据库和照片原文件缺一不可。数据库自动备份位于上传位置的 `backups` 子目录，但不会代替原文件备份，也不会自动形成电脑以外的副本。

手动备份可按以下顺序执行：

1. 暂停手机备份及其他上传、删除和编辑操作，留出备份窗口。
2. 在管理后台触发一次数据库备份，确认完成，并核对 `~/home-media/immich/library/backups` 中的最新文件。
3. 在 WSL 正常停止 Immich：

   ```bash
   cd ~/home-media/immich
   docker compose stop
   ```

4. 将整个 `~/home-media/immich` 复制到独立硬盘或异地存储，包含 `.env`、Compose 文件、原始媒体和最新数据库备份；如果自定义过上传或外部图库位置，还需备份对应目录。
5. 完成后恢复服务：

   ```bash
   docker compose start
   ```

6. 在空白测试环境按备份匹配版本的官方流程恢复，并验证代表性的照片、视频和相册。

该流程依赖备份窗口内没有继续修改资产。需持续写入场景时，按照官方对数据库与文件备份一致性的要求另行安排，不能只凭“复制成功”判定完整恢复可用。

Jellyfin 如需保留账户和播放记录，应停止服务后单独备份 `home-jellyfin-config` 命名卷。Windows 重装、Docker Desktop 重置或数据盘清理前，先验证独立备份。

## 15. 版本、更新与另一台电脑复刻

### 15.1 记录实际版本

```bash
cat ~/home-media/VERSIONS.txt
```

- Jellyfin `.env` 固定镜像摘要。
- Immich `.env` 固定具体发行版本，并保留该版本配套 Compose 文件。
- `VERSIONS.txt` 记录首次配置时选定的应用版本和 Docker 信息。

版本记录与本手册是两种内容：本手册说明部署方法，生成文件记录某次实际选择。固定版本不代替持续维护；镜像未来是否仍可下载也需要确认。需要长期离线恢复时，应另外保存所需镜像和数据。

### 15.2 更新

1. 先备份媒体、数据库及配置。
2. 阅读目标版本的升级说明。
3. Jellyfin 更新镜像引用；Immich 核对目标版本配套 Compose、环境文件与数据库兼容要求。
4. 在对应目录执行 `docker compose pull` 和 `docker compose up -d`。
5. 更新版本记录，重新验收网页、手机、照片读取和转码。

数据库迁移后，仅切回旧镜像不保证可回退。不要通过覆盖现有 `.env` 丢失密码、上传位置和加载文件设置。

### 15.3 迁移和复刻

- 只重建相同服务结构：在新电脑完成基础环境，使用本手册生成配置并验收。
- 重建同一应用版本：复制已经生成的配置和版本记录，再拉取相应镜像，不重新运行版本自动选择部分。
- 保留照片、账户和播放记录：还需迁移对应媒体、数据库及命名卷，不能只复制 Compose 文件。
- 恢复 Immich：选择与备份相容的版本，按官方恢复流程操作；本次未实测恢复。
- 新电脑没有 NVIDIA 显卡：先将 Jellyfin 的 `COMPOSE_FILE` 设为 `compose.yaml`，关闭后台硬件加速。

## 16. 常见问题

| 现象 | 优先检查 |
| --- | --- |
| Docker 只有 Client 或提示无法连接 | Docker Desktop 是否运行、WSL 集成是否启用 |
| 初始化脚本提示目录已存在 | 是否有已有配置或失败留下的文件；检查后继续对应步骤，避免覆盖 |
| 容器名或端口冲突 | 是否存在此前试装的 Immich 或 Jellyfin 实例 |
| 电脑打不开网页 | `docker compose ps`、日志、端口冲突、初始化进度 |
| 电脑正常、手机打不开 | Windows 实际网卡 IP、防火墙、Wi-Fi 隔离、本地网络权限 |
| 新增影视没有显示 | 媒体挂载路径、命名、手动或定时扫描 |
| 视频能播放、GPU 没有编码活动 | 是否发生视频转码，直接播放通常不编码 |
| GPU 配置后启动失败 | Windows 驱动、WSL2 后端、容器 GPU 分配与 FFmpeg 日志 |
| Immich 数据库启动失败 | 数据库是否使用 Linux 文件系统命名卷、内存与磁盘是否足够 |
| 手机后台上传不及时 | 相册权限、省电限制、后台 App 刷新和系统调度 |
| 拉取镜像失败 | Docker Desktop 网络或代理；终端代理不一定覆盖镜像拉取 |
| GitHub 配置下载失败 | WSL 中 curl 的网络、代理及请求结果 |
| Tailscale 访问失败 | 设备在线、访问策略、防火墙及 Jellyfin 远程访问设置 |
| C 盘持续减少 | Ubuntu 虚拟磁盘、Docker 数据盘、上传文件和缓存位置 |

## 17. 实机验收与待定事项

- [ ] 核实家用 CPU、内存及 WSL 可用资源。
- [ ] 核实约 300GB 空间所在分区，以及 WSL 与 Docker 数据位置。
- [ ] Windows 浏览器能打开 Jellyfin 和 Immich。
- [ ] 两套服务分别创建账户。
- [ ] Jellyfin 能扫描并播放测试电影。
- [ ] Immich 能上传、查看并下载测试照片。
- [ ] 手机浏览器可访问两个服务。
- [ ] Jellyfin 手机 App 登录和播放正常。
- [ ] Immich 手机 App 登录和测试相册上传正常。
- [ ] 主动降低码率后视频转码成功，日志确认 NVIDIA 编码器。
- [ ] 重启电脑并启动 Docker Desktop 后服务恢复。
- [ ] 如需外网访问，移动网络下的 Tailscale 测试通过。
- [ ] 保存实际生成的配置、版本记录和独立数据备份。
- [ ] 在空白环境完成至少一次备份恢复验证。

本文保留对话中已确认的方案和操作资料，不把尚未执行的服务部署、性能、手机连接或备份恢复写成完成事实。归档时的工具权限排障过程不作为家庭媒体部署步骤保存。
