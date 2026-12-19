# 更新日志

本项目遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

## 1.1.0 — 2026-12-19

面向 GitHub 开源发布的整理版本。

### 变更

- `public_base_url` 默认值改为空，移除个人部署域名；未配置时给出明确提示。
- `skip_certificate_verify` 默认值由 `true` 改为 `false`，新安装默认不跳过节点 TLS 证书校验。
- `/订阅转换` 现在允许省略格式：`/订阅转换 <订阅链接>` 会使用 `default_format`。
- 新增 `PLUGIN_VERSION` / 固定 User-Agent 版本号，插件内 `@register` 与元数据版本保持一致。
- 补充安装、配置、安全说明与 SubConverter 部署文档。
- 新增不使用 AstrBot 环境的单元测试（AstrBot 接口桩）与 GitHub Actions CI。
- 新增 MIT 许可证、安全策略、`.gitignore`、`.gitattributes` 与变更日志。

### 兼容性

- 已部署配置不受默认值变更影响：原有 `public_base_url`、`skip_certificate_verify` 等配置值会继续生效。
- 原有 `/订阅转换 <格式> <订阅链接>` 用法保持不变。

## 1.0.0 — 2026-11-07

首个可用版本。

- 通过 AstrBot 指令调用 SubConverter，生成 Mihomo、sing-box、Surge、Quantumult X、Loon 转换订阅链接。
- 支持内部地址转换验证、远程模板、emoji、UDP、`scv` 与额外参数。
- 默认仅管理员、仅私聊，支持群聊白名单；日志不记录原始订阅 URL。
- 默认拒绝 localhost、局域网、私有/保留 IP 作为订阅源。
