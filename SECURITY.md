# 安全策略

## 报告安全问题

请不要在公开 Issue 中粘贴以下内容：

- 真实的订阅链接、机场 Token 或转换后的订阅 URL；
- AstrBot、SubConverter 的管理员凭据或 Token；
- 服务器公网 IP、内部域名、群号等敏感部署信息。

优先使用 GitHub 仓库的 **Security → Report a vulnerability** 私下报告。如果该入口不可用，请通过作者 GitHub 主页公开的联系方式私下联系，并只提供复现所需的最少信息。

报告时建议说明：

- 受影响的版本（`metadata.yaml` / `CHANGELOG.md` 中的版本号）；
- 问题类型与影响范围；
- 最小复现步骤（请用 `example.com`、占位 Token 等脱敏数据）。

## 安全相关默认值

- `admin_only` 默认开启；
- `allow_group_usage` 默认关闭，开启后仍需要群号白名单；
- `allow_private_subscription_hosts` 默认关闭；
- `skip_certificate_verify` 默认关闭；
- 插件不会在日志中记录输入/输出的订阅 URL。

## 部署方责任

本插件不是网络隔离组件。管理员应自行：

- 给 SubConverter 配置访问控制和请求频率限制；
- 不把未受保护的 SubConverter 直接暴露在公网；
- 通过防火墙/容器网络限制 SubConverter 能访问的网段；
- 保护 AstrBot 管理权限，不在公开渠道分享转换后的订阅链接；
- 仅使用可信的远程模板来源。
