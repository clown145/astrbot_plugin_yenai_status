# 状态面板

面向 AstrBot 的图片状态插件，用一张状态图汇总机器人平台、消息统计和主机资源信息。支持 OneBot、Telegram 和 Discord；其他平台会自动回退到 AstrBot 提供的基础状态，不展示无法可靠获取的字段。

## 功能

- 展示操作系统、主机名、运行时间和插件数量
- 展示 CPU、内存、Python 进程、磁盘、网络和磁盘 IO
- 生成 CPU、内存、网络与磁盘 IO 监控曲线
- 可选展示进程列表、网站连通性、Redis、FastFetch 和 NVIDIA GPU 信息
- 按平台实例和机器人账号持久化消息收发及图片统计
- 支持远程背景、内置背景和自定义回退头像
- 管理员权限保护、渲染超时和有界背景缓存

## 兼容性

- AstrBot `>=4.16,<5`
- Python `>=3.10`
- OneBot 使用 AstrBot 官方 `aiocqhttp` 适配器

## 安装

将插件目录放入 AstrBot 的 `data/plugins/`：

```text
data/plugins/astrbot_plugin_yenai_status/
```

随后在 AstrBot 使用的 Python 环境中安装依赖：

```bash
uv pip install --python .venv/bin/python -r data/plugins/astrbot_plugin_yenai_status/requirements.txt
```

重新加载插件或重启 AstrBot 后生效。

## 指令

指令前缀由 AstrBot 统一配置，表中不包含前缀。

| 指令 | 别名 | 说明 |
| --- | --- | --- |
| `状态` | `zt` | 显示当前平台和常规主机状态 |
| `状态pro` | `状态p`、`ztp` | 显示全部平台、进程列表和网站测试 |
| `监控` | `状态监控` | 显示资源监控曲线 |
| `状态原图` | `原图` | 返回当前会话最近一次使用的背景原图 |

默认情况下，`状态`、`状态 Pro` 和 `监控` 都仅允许管理员使用。普通 `状态` 不采集进程列表和网站测试，即使相关显示开关已开启；这些开关控制的是状态 Pro 中的显示行为。状态指令不接受额外参数。

## 平台数据

| 平台 | 身份与头像 | 联系信息 | 消息统计 |
| --- | --- | --- | --- |
| OneBot | 登录昵称、QQ 头像、实现版本和在线状态 | 好友、群组、群成员 | 收、发、图片 |
| Telegram | Bot API 身份、回退头像和运行状态 | 官方 API 不提供机器人加入的全部群组列表，因此不显示 | 收、发、图片 |
| Discord | 机器人昵称、Discord 头像和运行状态 | 服务器、可用成员数 | 收、发、图片 |
| 其他平台 | AstrBot 适配器名称、运行状态和回退头像 | 不显示 | 不显示 |

消息统计来自 AstrBot 的消息事件与发送后钩子，并按 `平台实例 ID:机器人 ID` 存储。它反映插件可观察到的消息，不等同于协议端绝对流量；其他插件绕过 AstrBot 事件链直接发送的消息可能无法计入。

## 配置

| 配置分组 | 主要内容 |
| --- | --- |
| 权限 | 普通状态、状态 Pro 和监控是否仅限管理员 |
| 显示内容 | Python、SWAP、GPU、进程、FastFetch 及进程数量 |
| 监控与统计 | 后台采样、历史长度、采样与统计保存间隔 |
| OneBot 数据采集 | OneBot API 超时时间 |
| 状态背景 | 背景 URL、内置背景、请求超时、回退头像地址和缓存上限 |
| 网站连通性测试 | 测试开关、超时和站点列表 |
| Redis | Redis 信息开关、连接地址和超时 |
| 图片渲染 | JPEG 图片质量、单次渲染超时和渲染队列等待超时 |

### 背景与回退头像

背景可使用远程 URL 或插件内置图片。内置背景填写 `random` 时会随机选择。

“回退头像地址”支持以下形式：

- 本地绝对路径
- `~` 开头的用户目录路径
- 相对于插件目录的路径
- HTTP 或 HTTPS URL

URL 图片会下载并缓存为内联资源，大小限制为 8 MB。留空、下载失败或文件不可读时使用插件内置头像。状态背景远程下载只接受 JPEG、PNG 和 WebP，单张大小限制为 10 MB，并按会话数和总大小做 LRU 缓存；留空或下载失败时使用插件内置背景。

## 可选增强

- `fastfetch`：安装后自动展示系统摘要
- `nvidia-smi`：存在时自动展示 NVIDIA GPU
- Redis：需要在插件配置中启用并提供连接地址

这些功能不可用时不会阻止状态图生成。

## 隐私说明

状态图可能包含主机名、磁盘挂载点、进程名称、平台账号信息和 Redis 信息。默认情况下三类状态指令均要求管理员权限；如关闭权限限制，请确认对应群组成员可以接受这些信息的泄露风险。

AstrBot 的自定义 HTML 渲染可能使用远程 T2I 服务，渲染请求会包含页面实际展示的状态数据。对主机信息有隐私要求时，建议配置自托管 T2I 服务；插件不会把平台实例 ID、机器人 self ID 或原始监控曲线额外发送给渲染服务。

## 扩展平台

平台采集逻辑位于 `collectors/platforms/`。新增平台时实现 `PlatformStatusProvider`，再注册到 `PlatformProviderRegistry`；未适配平台会由通用提供者处理。

## 致谢

本插件的状态与监控页面模板、样式、图标资源及整体视觉设计移植并改编自 [yenai-plugin](https://github.com/yeyang52/yenai-plugin)。

特别感谢原作者 [yeyang](https://github.com/yeyang52) 以及 yenai-plugin 的所有贡献者公开并持续维护原项目，为本次 AstrBot 移植提供了可靠基础。

- 原项目 GitHub：[yeyang52/yenai-plugin](https://github.com/yeyang52/yenai-plugin)
- 原项目 Gitee 镜像：[yeyang52/yenai-plugin](https://gitee.com/yeyang52/yenai-plugin)

本项目是面向 AstrBot 的第三方移植版本，并非原项目的官方 AstrBot 适配。

## 许可

本插件基于原项目进行移植和修改，遵循 [GNU General Public License v3.0](./LICENSE)，并保留原项目署名与许可声明。
