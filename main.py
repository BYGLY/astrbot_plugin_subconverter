"""
AstrBot SubConverter 订阅转换插件
命令：/订阅转换 [格式] <订阅链接>、/转换帮助

安全默认值：
- 仅管理员可用
- 仅私聊可用
- 不在日志中记录订阅 URL
- 默认拒绝 localhost / 私有 IP 作为订阅源
- 默认不跳过节点 TLS 证书验证（scv=false）
"""

import asyncio
import ipaddress
import re
import urllib.error
import urllib.parse
import urllib.request
from typing import Optional

from astrbot.api import AstrBotConfig, logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.star import Context, Star, register

PLUGIN_VERSION = "1.1.0"
USER_AGENT = f"AstrBot-SubConverter-Plugin/{PLUGIN_VERSION}"


FORMAT_MAP = {
    "clash": "clash",
    "mihomo": "clash",
    "clash-meta": "clash",
    "meta": "clash",
    "singbox": "singbox",
    "sing-box": "singbox",
    "sing_box": "singbox",
    "surge": "surge",
    "quanx": "quanx",
    "quantumultx": "quanx",
    "quantumult-x": "quanx",
    "loon": "loon",
}

FORMAT_NAMES = {
    "clash": "Mihomo / Clash Meta",
    "singbox": "sing-box",
    "surge": "Surge",
    "quanx": "Quantumult X",
    "loon": "Loon",
}


def _truthy(value) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def _validate_subscription_url(url: str, allow_private: bool, max_length: int) -> Optional[str]:
    if not url or len(url) > max_length:
        return f"订阅链接不能为空，且长度不能超过 {max_length} 个字符。"

    try:
        parsed = urllib.parse.urlsplit(url)
    except ValueError:
        return "订阅链接格式不正确。"

    if parsed.scheme not in {"http", "https"}:
        return "订阅链接只支持 http:// 或 https://。"
    if not parsed.hostname:
        return "订阅链接缺少主机名。"
    if parsed.username or parsed.password:
        return "不支持在 URL 中嵌入用户名或密码。"

    host = parsed.hostname.rstrip(".").lower()
    if not allow_private:
        if host == "localhost" or host.endswith(".localhost") or host.endswith(".local"):
            return "出于安全考虑，默认不允许 localhost 或 .local 订阅地址。"
        try:
            ip = ipaddress.ip_address(host)
            if not ip.is_global:
                return "出于安全考虑，默认不允许私有、环回或保留 IP 作为订阅地址。"
        except ValueError:
            pass

    return None


def _build_url(base_url: str, target: str, source_url: str, config: dict) -> str:
    params = {
        "target": target,
        "url": source_url,
        "emoji": str(_truthy(config.get("emoji", True))).lower(),
        "scv": str(_truthy(config.get("skip_certificate_verify", False))).lower(),
        "udp": str(_truthy(config.get("udp", True))).lower(),
    }

    template_url = str(config.get("remote_config_url", "") or "").strip()
    if template_url and (target == "clash" or not _truthy(config.get("template_only_for_clash", True))):
        params["config"] = template_url

    extra = str(config.get("extra_params", "") or "").strip()
    if extra:
        for item in extra.split("&"):
            if not item:
                continue
            key, sep, value = item.partition("=")
            key = key.strip()
            if not sep or not key:
                continue
            if key.lower() in {"target", "url", "config", "token"}:
                continue
            params[key] = value

    return base_url.rstrip("/") + "/sub?" + urllib.parse.urlencode(params)


def _request_conversion(url: str, timeout: int) -> tuple[bool, str]:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT},
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status = getattr(response, "status", 200)
            body = response.read(4096)
            if status < 200 or status >= 300:
                return False, f"SubConverter 返回 HTTP {status}。"
            if not body:
                return False, "SubConverter 返回了空内容。"
            sample = body.decode("utf-8", errors="replace").strip().lower()
            if sample.startswith(("error", "failed", "fetch failed")):
                return False, "SubConverter 返回错误信息：" + sample[:180]
            return True, f"HTTP {status}"
    except urllib.error.HTTPError as exc:
        return False, f"SubConverter 返回 HTTP {exc.code}。"
    except urllib.error.URLError as exc:
        reason = getattr(exc, "reason", exc)
        return False, f"无法连接 SubConverter：{reason}"
    except Exception as exc:
        return False, f"转换测试失败：{type(exc).__name__}: {exc}"


@register(
    "astrbot_plugin_subconverter",
    "BYGLY",
    "通过 SubConverter 将机场订阅转换为多种客户端格式。",
    PLUGIN_VERSION,
)
class SubConverterPlugin(Star):
    def __init__(self, context: Context, config: AstrBotConfig):
        super().__init__(context)
        self.config = config

    def _cfg(self, key, default=None):
        try:
            value = self.config.get(key, default)
            return default if value is None else value
        except Exception:
            return default

    def _group_allowed(self, event: AstrMessageEvent) -> bool:
        if not _truthy(self._cfg("allow_group_usage", False)):
            return False
        group_id = str(event.get_group_id() or "")
        if not group_id:
            return False
        raw = str(self._cfg("allowed_group_ids", "") or "")
        allowed = {x.strip() for x in re.split(r"[\s,，;；]+", raw) if x.strip()}
        return bool(group_id and group_id in allowed)

    @filter.command("订阅转换")
    async def convert_subscription(
        self,
        event: AstrMessageEvent,
        format_name: str = "",
        subscription_url: str = "",
    ):
        """用法：/订阅转换 [格式] <订阅链接>。格式：clash、singbox、surge、quanx、loon。"""
        if _truthy(self._cfg("admin_only", True)) and not event.is_admin():
            yield event.plain_result("当前插件仅允许 AstrBot 管理员使用。")
            return

        is_private = False
        try:
            is_private = bool(event.is_private_chat())
        except Exception:
            is_private = False

        if not is_private and not self._group_allowed(event):
            yield event.plain_result(
                "为保护订阅凭据，插件默认仅允许私聊使用。\n"
                "如需群聊使用，请在插件配置中开启群聊，并填写允许的群号白名单。"
            )
            return

        # AstrBot 命令解析器会按空格拆分参数；链接应作为一个完整参数输入。
        # 允许省略格式：/订阅转换 https://example.com/subscribe?... 使用 default_format。
        raw_format = (format_name or "").strip()
        source_url = (subscription_url or "").strip()
        if not source_url and raw_format.lower().startswith(("http://", "https://")):
            source_url = raw_format
            raw_format = ""
        if not raw_format:
            raw_format = str(self._cfg("default_format", "clash") or "clash").strip()
        fmt_key = raw_format.lower()
        target = FORMAT_MAP.get(fmt_key)
        if not target:
            yield event.plain_result(
                "不支持的转换格式。\n"
                "可用格式：clash、mihomo、singbox、surge、quanx、loon\n"
                "示例：/订阅转换 clash https://example.com/subscribe?token=xxx"
            )
            return

        max_length = int(self._cfg("max_subscription_url_length", 4096) or 4096)
        error = _validate_subscription_url(
            source_url,
            _truthy(self._cfg("allow_private_subscription_hosts", False)),
            max_length,
        )
        if error:
            yield event.plain_result(error)
            return

        public_base = str(self._cfg("public_base_url", "") or "").strip().rstrip("/")
        if not public_base:
            yield event.plain_result("尚未配置公网转换地址，请在插件配置中填写 public_base_url。")
            return
        parsed_base = urllib.parse.urlsplit(public_base)
        if parsed_base.scheme not in {"http", "https"} or not parsed_base.netloc:
            yield event.plain_result("公网转换地址格式不正确，必须以 http:// 或 https:// 开头。")
            return

        result_url = _build_url(public_base, target, source_url, self.config)

        if _truthy(self._cfg("verify_conversion", True)):
            internal_base = str(self._cfg("internal_base_url", "") or "").strip().rstrip("/")
            if not internal_base:
                yield event.plain_result("已生成转换链接，但未配置内部地址，无法执行转换测试。")
                return
            test_url = _build_url(internal_base, target, source_url, self.config)
            timeout = max(5, min(90, int(self._cfg("timeout", 25) or 25)))
            ok, detail = await asyncio.to_thread(_request_conversion, test_url, timeout)
            if not ok:
                # 不输出 source_url 或带 token 的测试 URL；对上游错误文本做一次脱敏。
                safe_detail = detail.replace(source_url, "[订阅地址已隐藏]")
                safe_detail = safe_detail.replace(
                    urllib.parse.quote(source_url, safe=""), "[订阅地址已隐藏]"
                )
                logger.warning("SubConverter conversion check failed: %s", safe_detail)
                yield event.plain_result(
                    "转换失败，SubConverter 未能成功处理这条订阅。\n"
                    f"原因：{safe_detail}\n"
                    "请检查 SubConverter 服务、订阅源可达性及远程模板是否能下载。"
                )
                return
            verification = f"转换测试：成功（{detail}）"
        else:
            verification = "转换测试：已跳过"

        # 不记录、不复述原始订阅地址。转换 URL 本身含有订阅凭据，应按密码保管。
        yield event.plain_result(
            "✅ 订阅转换成功\n"
            f"目标格式：{FORMAT_NAMES[target]}\n"
            f"{verification}\n\n"
            "转换订阅地址：\n"
            f"{result_url}\n\n"
            "⚠️ 此链接包含订阅凭据，请勿转发到公开群聊或公开网页。"
        )

    @filter.command("转换帮助")
    async def converter_help(self, event: AstrMessageEvent):
        """查看订阅转换插件的命令帮助。"""
        yield event.plain_result(
            "SubConverter 订阅转换\n\n"
            "用法：/订阅转换 [格式] <订阅链接>\n"
            "不写格式时使用配置中的 default_format（默认 clash）。\n\n"
            "支持格式：\n"
            "clash / mihomo：Mihomo、Clash Meta\n"
            "singbox：sing-box\n"
            "surge：Surge\n"
            "quanx：Quantumult X\n"
            "loon：Loon\n\n"
            "示例：\n"
            "/订阅转换 clash https://example.com/subscribe?token=xxx\n"
            "/订阅转换 https://example.com/subscribe?token=xxx\n\n"
            "转换结果含订阅凭据，请尽量在私聊中使用。"
        )
