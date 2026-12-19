<p align="center">
  <img src="logo.png" width="140" height="140" alt="SubConverter 插件 Logo">
</p>

# AstrBot SubConverter 订阅转换插件

通过 AstrBot 指令调用 [SubConverter](https://github.com/tindy2013/subconverter)，把已有的机场/节点订阅转换为 Mihomo、sing-box、Surge、Quantumult X、Loon 等客户端格式，并返回可直接导入客户端的远程转换订阅链接。

- 当前版本：1.1.0
- 适用 AstrBot：`>=4.28.0,<5`

> 本插件不内置 SubConverter 服务，也不保存、解析或转发你的订阅内容；它只负责构造并验证 SubConverter 的转换链接。请自行部署并维护 SubConverter。

## 功能

- `/订阅转换 [格式] <订阅链接>`：生成对应客户端的远程转换订阅链接。
- 支持 Mihomo / Clash Meta、sing-box、Surge、Quantumult X、Loon。
- 可选远程配置模板（默认 ACL4SSR Full，仅用于 Clash/Mihomo）。
- 生成链接前可先用内部地址请求一次 SubConverter，确认订阅与模板实际转换成功。
- 支持 emoji、UDP、跳过 TLS 证书验证（`scv`）以及额外的 SubConverter 参数。
- 安全默认值：仅管理员、仅私聊、日志不记录原始订阅 URL、默认拒绝内网/私有地址作为订阅源。

## 前置条件

1. 一个可正常运行的 SubConverter 服务。
2. AstrBot `>=4.28.0,<5`。
3. 本插件不需要额外的 Python 第三方依赖（只需要 AstrBot 自带环境）。

## 安装

### 方式一：放入插件目录

将整个 `astrbot_plugin_subconverter` 目录放到 AstrBot 的 `data/plugins/` 下：

```text
<AstrBot>/data/plugins/astrbot_plugin_subconverter/
├── main.py
├── metadata.yaml
├── _conf_schema.json
├── __init__.py
├── requirements.txt
└── README.md
```

然后在 AstrBot WebUI → 插件 页面点击重载。

### 方式二：上传 ZIP

将本仓库打包为 ZIP（根目录直接包含 `main.py`、`metadata.yaml` 等文件，不要再套一层目录），在 AstrBot WebUI 的插件页上传并重载。

### 方式三：从 GitHub 克隆

```bash
cd <AstrBot>/data/plugins
git clone https://github.com/BYGLY/astrbot_plugin_subconverter.git
```

重载插件后生效。**重载插件不需要重启 AstrBot 进程**。

## 配置

进入 AstrBot WebUI → 插件 → **SubConverter 订阅转换** → 配置。

| 配置项 | 默认值 | 说明 |
|---|---|---|
| `public_base_url` | 空（必填） | 返回给用户的 SubConverter 公网地址，例如 `https://subconverter.example.com`。生成的订阅链接使用该地址。 |
| `internal_base_url` | `http://127.0.0.1:25500` | AstrBot 所在机器访问 SubConverter 的地址，用于实际请求一次转换做验证。 |
| `verify_conversion` | 开 | 生成链接前先通过内部地址执行一次转换验证。 |
| `default_format` | `clash` | 用户省略格式时使用的默认格式：`clash` / `singbox` / `surge` / `quanx` / `loon`。 |
| `remote_config_url` | ACL4SSR Full | 远程配置模板 URL；留空则不附加模板。 |
| `template_only_for_clash` | 开 | 只在 Clash/Mihomo 时附加 Clash INI 模板，避免误用于其他格式。 |
| `emoji` | 开 | 对应 SubConverter `emoji` 参数，启用 Emoji 节点名称。 |
| `skip_certificate_verify` | 关 | 对应 `scv=true`，跳过节点 TLS 证书验证。会降低 TLS 安全性，仅在确有需要时启用。 |
| `udp` | 开 | 对应 `udp=true` 参数；实际可用性取决于节点和客户端。 |
| `extra_params` | 空 | 额外转换参数，格式 `key=value&key2=value2`。`url`、`target`、`config`、`token` 等核心参数会被忽略。 |
| `admin_only` | 开 | 仅允许 AstrBot 管理员使用。 |
| `allow_group_usage` | 关 | 是否允许在群聊使用。关闭时只允许私聊。 |
| `allowed_group_ids` | 空 | 群聊白名单，每行或逗号分隔一个群号；`allow_group_usage` 开启后仍需命中该列表。 |
| `timeout` | `25` | 内部转换验证超时时间（秒），范围 5–90。 |
| `max_subscription_url_length` | `4096` | 允许输入的订阅 URL 最大长度。 |
| `allow_private_subscription_hosts` | 关 | 允许订阅地址指向 localhost、局域网或私有 IP。默认关闭。 |

### 必填项：public_base_url

`public_base_url` 默认留空，插件会在未配置时拒绝生成链接并提示。请填写 **SubConverter 的公网访问地址**，例如：

```text
https://subconverter.example.com
```

而不是 AstrBot 的 WebUI 地址。

### 内部地址：internal_base_url

- 如果 AstrBot 与 SubConverter 在同一台机器：使用 `http://127.0.0.1:25500`。
- 如果不在同一台机器：填写 AstrBot 能访问到的 SubConverter 地址。
- `verify_conversion` 开启时，插件会用这个地址请求一次转换；它不会出现在返回给用户的链接里。

### 远程模板

`remote_config_url` 默认使用 ACL4SSR 的 Full 配置：

```text
https://rules.acl4ssr.net/Clash/config/ACL4SSR_Online_Full.ini
```

这是第三方远程资源。若你的服务器无法访问它，可以换成自己的镜像或自托管地址，或者留空。`template_only_for_clash` 默认开启，避免把 Clash 的 INI 模板用于 sing-box/Surge 等格式。

## 使用

### 命令

```text
/订阅转换 [格式] <订阅链接>
/转换帮助
```

格式可省略；省略时使用 `default_format`（默认 `clash`）。

### 支持的格式

| 输入格式 | SubConverter target |
|---|---|
| `clash`、`mihomo`、`clash-meta`、`meta` | `clash` |
| `singbox`、`sing-box`、`sing_box` | `singbox` |
| `surge` | `surge` |
| `quanx`、`quantumultx`、`quantumult-x` | `quanx` |
| `loon` | `loon` |

### 示例

```text
/订阅转换 clash https://example.com/subscribe?token=YOUR_TOKEN
/订阅转换 singbox https://example.com/subscribe?token=YOUR_TOKEN
/订阅转换 https://example.com/subscribe?token=YOUR_TOKEN
```

第三条命令省略格式，会使用配置项 `default_format`。

成功时返回类似：

```text
✅ 订阅转换成功
目标格式：Mihomo / Clash Meta
转换测试：成功（HTTP 200）

转换订阅地址：
https://subconverter.example.com/sub?target=clash&url=https%3A%2F%2Fexample.com%2Fsubscribe%3Ftoken%3DYOUR_TOKEN&emoji=true&scv=false&udp=true&config=https%3A%2F%2Frules.acl4ssr.net%2FClash%2Fconfig%2FACL4SSR_Online_Full.ini

⚠️ 此链接包含订阅凭据，请勿转发到公开群聊或公开网页。
```

返回的是**远程转换订阅 URL**，客户端后续通过该 URL 拉取配置，不会把整份 YAML 直接发到聊天中。

### 失败提示

- `verify_conversion` 开启且转换失败时，不会返回转换链接，只返回失败原因。
- 如果 `internal_base_url` 留空且开启了验证，会提示无法执行转换测试。
- 原始订阅地址不会出现在失败日志或回复中。

## SubConverter 部署提示

本插件不负责安装 SubConverter。一个常见部署方式：

```text
Internet ── HTTPS ──> https://subconverter.example.com ──> 127.0.0.1:25500 (SubConverter)
AstrBot ── 内网/本机 ──> http://127.0.0.1:25500
```

- `public_base_url` 填公网地址；
- `internal_base_url` 填 AstrBot 能直连的地址；
- 不要把未加访问保护的 SubConverter 直接暴露在公网；
- 建议为 SubConverter 配置反向代理、访问控制、请求频率限制，并限制其可访问的网络范围。

## 安全说明

订阅 URL 和生成的转换 URL 都可能包含机场 Token，应按密码保管。

本插件当前采取的措施：

- 默认仅 AstrBot 管理员可用；
- 默认仅私聊可用；群聊必须显式开启并配置白名单；
- 回复和日志不会输出原始订阅地址；转换 URL 只在成功回复中返回；
- 默认拒绝 `localhost`、`.localhost`、`.local` 以及非全局 IP 字面量作为订阅源；
- 默认 `scv=false`，即不跳过节点 TLS 证书验证；
- `extra_params` 中不允许覆盖 `url`、`target`、`config`、`token` 等核心参数。

需要注意的限制：

- 内网地址检查只检查 URL 中的主机名/字面 IP，**不做 DNS 解析和重绑定防护**。域名解析到内网地址的情况无法靠该检查完全阻止。若你的 SubConverter 面向不可信用户，请通过网络隔离、出口防火墙和 SubConverter 自身限制来防护。
- `allow_private_subscription_hosts=true` 会放开上述内网限制，只应在受信任的部署中使用。
- `skip_certificate_verify=true` 会降低 TLS 安全性，请仅在明确需要兼容自签证书节点时开启。
- 远程模板由第三方提供；模板内容变化、不可达或包含额外规则时，插件不承担责任。
- 本插件不是 SubConverter 的替代品，也不对节点可用性、订阅服务本身的合法性作任何保证。

如果发现安全问题，请通过仓库的 Issue 或私下渠道联系作者，并避免在公开 Issue 中粘贴真实订阅链接或 Token。

## 开发与测试

仓库包含不需要安装 AstrBot 的单元测试（测试中使用 AstrBot 接口桩）：

```bash
python -m unittest discover -s tests -v
```

也可以先做语法检查：

```bash
python -m compileall -q main.py tests
```

测试覆盖：

- 订阅 URL 校验（协议、凭据、localhost、私有 IP、长度等）；
- 转换 URL 构造（格式、模板、emoji/scv/udp、额外参数与核心参数保护）；
- 命令权限（管理员、私聊、群聊白名单）；
- 格式解析与省略格式时的 `default_format`；
- 转换验证成功、失败、跳过；
- `public_base_url` 未配置等边界情况。

### 项目结构

```text
astrbot_plugin_subconverter/
├── .github/workflows/ci.yml   # GitHub Actions：语法检查 + 单元测试
├── .gitignore
├── .gitattributes
├── CHANGELOG.md
├── LICENSE                    # MIT
├── logo.png                   # 插件 Logo（256×256）
├── README.md
├── SECURITY.md
├── __init__.py
├── _conf_schema.json          # AstrBot 插件配置 Schema
├── main.py                    # 插件实现
├── metadata.yaml              # AstrBot 插件元数据
├── requirements.txt           # 无第三方依赖
└── tests/
    └── test_subconverter.py   # 单元测试（含 AstrBot 接口桩）
```

## 更新日志

见 [CHANGELOG.md](CHANGELOG.md)。

## 许可证

[MIT](LICENSE)

## 免责声明

本项目仅提供订阅转换链接的生成与验证能力，不提供任何订阅、节点或代理服务。使用者应遵守所在地区法律法规及所使用服务的条款，对自行配置的 SubConverter、订阅源和模板负责。
