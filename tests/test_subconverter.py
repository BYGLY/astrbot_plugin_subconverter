"""SubConverter 插件单元测试。

不依赖 AstrBot 安装：测试会在导入 main.py 前注入最小 AstrBot 接口桩。
运行：python -m unittest discover -s tests -v
"""

import asyncio
import importlib.util
import json
import sys
import types
import unittest
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]


def _install_astrbot_stubs():
    """注入最小 AstrBot API 桩，使 main.py 可以在普通 Python 环境中导入。"""
    warnings = []

    def _warn(*args, **kwargs):
        warnings.append(args)

    logger = types.SimpleNamespace(
        warning=_warn,
        info=lambda *a, **k: None,
        error=lambda *a, **k: None,
        debug=lambda *a, **k: None,
    )

    class CommandFilter:
        @staticmethod
        def command(*args, **kwargs):
            def decorator(func):
                return func

            return decorator

    astrbot = types.ModuleType("astrbot")
    astrbot.__path__ = []  # 标记为 package

    api = types.ModuleType("astrbot.api")
    api.AstrBotConfig = dict
    api.logger = logger

    event_mod = types.ModuleType("astrbot.api.event")
    event_mod.AstrMessageEvent = type("AstrMessageEvent", (), {})
    event_mod.filter = types.SimpleNamespace(command=CommandFilter.command)

    star_mod = types.ModuleType("astrbot.api.star")
    star_mod.Context = type("Context", (), {})

    class Star:
        def __init__(self, context=None):
            self.context = context

    star_mod.Star = Star

    def register(*args, **kwargs):
        def decorator(cls):
            return cls

        return decorator

    star_mod.register = register

    sys.modules["astrbot"] = astrbot
    sys.modules["astrbot.api"] = api
    sys.modules["astrbot.api.event"] = event_mod
    sys.modules["astrbot.api.star"] = star_mod
    return warnings


WARNINGS = _install_astrbot_stubs()

_spec = importlib.util.spec_from_file_location("subconverter_main", ROOT / "main.py")
mod = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = mod
_spec.loader.exec_module(mod)

DEFAULT_CONFIG = {
    "public_base_url": "https://sub.example.com",
    "internal_base_url": "http://127.0.0.1:25500",
    "verify_conversion": True,
    "default_format": "clash",
    "remote_config_url": "https://rules.example.com/ACL4SSR.ini",
    "template_only_for_clash": True,
    "emoji": True,
    "skip_certificate_verify": False,
    "udp": True,
    "extra_params": "",
    "admin_only": True,
    "allow_group_usage": False,
    "allowed_group_ids": "",
    "timeout": 25,
    "max_subscription_url_length": 4096,
    "allow_private_subscription_hosts": False,
}


class Result:
    def __init__(self, text):
        self.text = text


class DummyEvent:
    def __init__(self, *, group_id="", admin=True, private=True):
        self.group_id = group_id
        self.admin = admin
        self.private = private

    def is_admin(self):
        return self.admin

    def is_private_chat(self):
        return self.private

    def get_group_id(self):
        return self.group_id

    def plain_result(self, text):
        return Result(text)


def make_plugin(**overrides):
    config = dict(DEFAULT_CONFIG)
    config.update(overrides)
    return mod.SubConverterPlugin(None, config)


def run_convert(plugin, event, format_name="", subscription_url=""):
    async def _collect():
        return [
            item.text
            async for item in plugin.convert_subscription(
                event, format_name, subscription_url
            )
        ]

    return asyncio.run(_collect())


def run_help(plugin, event):
    async def _collect():
        return [item.text async for item in plugin.converter_help(event)]

    return asyncio.run(_collect())


class TestHelpers(unittest.TestCase):
    def test_truthy(self):
        for value in (True, 1, "1", "true", "YES", "on", " yes "):
            self.assertTrue(mod._truthy(value), value)
        for value in (False, 0, None, "", "0", "no", "off", "false"):
            self.assertFalse(mod._truthy(value), value)

    def test_validate_public_urls(self):
        for url in (
            "https://example.com/sub?token=abc",
            "http://example.com/subscribe",
            "https://sub.example.com/",
            "https://example.com:8443/sub",
        ):
            self.assertIsNone(
                mod._validate_subscription_url(url, False, 4096), url
            )

    def test_rejects_bad_scheme_and_credentials(self):
        for url in (
            "ftp://example.com/sub",
            "file:///etc/passwd",
            "https://user:pass@example.com/sub",
            "not-a-url",
            "",
        ):
            self.assertIsNotNone(
                mod._validate_subscription_url(url, False, 4096), url
            )

    def test_rejects_private_hosts_by_default(self):
        for url in (
            "http://localhost/sub",
            "http://foo.localhost/sub",
            "http://router.local/sub",
            "http://127.0.0.1/sub",
            "http://10.0.0.1/sub",
            "http://192.168.1.10/sub",
            "http://172.16.0.1/sub",
            "http://0.0.0.0/sub",
            "http://[::1]/sub",
            "http://[fe80::1]/sub",
        ):
            self.assertIsNotNone(
                mod._validate_subscription_url(url, False, 4096), url
            )

    def test_allows_private_hosts_when_explicitly_enabled(self):
        for url in (
            "http://localhost/sub",
            "http://127.0.0.1:25500/sub",
            "http://192.168.1.10/sub",
            "http://[::1]/sub",
        ):
            self.assertIsNone(
                mod._validate_subscription_url(url, True, 4096), url
            )

    def test_url_length_limit(self):
        url = "https://example.com/" + "a" * 100
        self.assertIsNotNone(mod._validate_subscription_url(url, False, 50))
        self.assertIsNone(mod._validate_subscription_url(url, False, 1000))

    def test_build_url_clash_defaults(self):
        config = {
            "emoji": True,
            "skip_certificate_verify": False,
            "udp": True,
            "remote_config_url": "https://rules.example.com/template.ini",
            "template_only_for_clash": True,
        }
        url = mod._build_url(
            "https://sub.example.com/",
            "clash",
            "https://example.com/sub?token=secret",
            config,
        )
        parsed = urlsplit(url)
        self.assertEqual(parsed.scheme, "https")
        self.assertEqual(parsed.netloc, "sub.example.com")
        self.assertEqual(parsed.path, "/sub")
        query = parse_qs(parsed.query)
        self.assertEqual(query["target"], ["clash"])
        self.assertEqual(query["url"], ["https://example.com/sub?token=secret"])
        self.assertEqual(query["emoji"], ["true"])
        self.assertEqual(query["scv"], ["false"])
        self.assertEqual(query["udp"], ["true"])
        self.assertEqual(
            query["config"], ["https://rules.example.com/template.ini"]
        )

    def test_build_url_scv_defaults_to_false(self):
        url = mod._build_url(
            "https://sub.example.com", "clash", "https://example.com/sub", {}
        )
        self.assertEqual(parse_qs(urlsplit(url).query)["scv"], ["false"])

    def test_template_only_for_clash(self):
        config = {
            "remote_config_url": "https://rules.example.com/template.ini",
            "template_only_for_clash": True,
            "emoji": False,
            "skip_certificate_verify": True,
            "udp": False,
        }
        singbox = mod._build_url(
            "https://sub.example.com", "singbox", "https://example.com/sub", config
        )
        query = parse_qs(urlsplit(singbox).query)
        self.assertNotIn("config", query)
        self.assertEqual(query["emoji"], ["false"])
        self.assertEqual(query["scv"], ["true"])
        self.assertEqual(query["udp"], ["false"])

        config["template_only_for_clash"] = False
        singbox = mod._build_url(
            "https://sub.example.com", "singbox", "https://example.com/sub", config
        )
        self.assertIn("config", parse_qs(urlsplit(singbox).query))

    def test_extra_params_and_core_parameter_protection(self):
        config = {
            "extra_params": (
                "list=true&target=evil&url=https://evil.example&config=https://evil&"
                "token=evil&rename=abc&emoji=false"
            ),
            "remote_config_url": "https://rules.example.com/template.ini",
            "template_only_for_clash": True,
        }
        url = mod._build_url(
            "https://sub.example.com", "clash", "https://example.com/sub", config
        )
        query = parse_qs(urlsplit(url).query)
        self.assertEqual(query["target"], ["clash"])
        self.assertEqual(query["url"], ["https://example.com/sub"])
        self.assertEqual(
            query["config"], ["https://rules.example.com/template.ini"]
        )
        self.assertNotIn("token", query)
        self.assertEqual(query["list"], ["true"])
        self.assertEqual(query["rename"], ["abc"])
        self.assertEqual(query["emoji"], ["false"])

    def test_format_aliases(self):
        for alias, target in {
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
        }.items():
            self.assertEqual(mod.FORMAT_MAP[alias], target)

    def test_schema_security_defaults(self):
        schema = json.loads((ROOT / "_conf_schema.json").read_text(encoding="utf-8"))
        self.assertEqual(schema["public_base_url"]["default"], "")
        self.assertIs(schema["skip_certificate_verify"]["default"], False)
        self.assertIs(schema["admin_only"]["default"], True)
        self.assertIs(schema["allow_group_usage"]["default"], False)
        self.assertIs(schema["allow_private_subscription_hosts"]["default"], False)
        self.assertIs(schema["verify_conversion"]["default"], True)


class TestPermissions(unittest.TestCase):
    def test_admin_only(self):
        plugin = make_plugin(admin_only=True)
        event = DummyEvent(admin=False, private=True)
        output = run_convert(plugin, event, "clash", "https://example.com/sub")
        self.assertIn("管理员", output[0])

    def test_default_private_only(self):
        plugin = make_plugin()
        event = DummyEvent(admin=True, private=False, group_id="123456")
        output = run_convert(plugin, event, "clash", "https://example.com/sub")
        self.assertIn("仅允许私聊", output[0])

    def test_group_whitelist(self):
        plugin = make_plugin(
            allow_group_usage=True, allowed_group_ids="123456\n999999"
        )
        event = DummyEvent(admin=True, private=False, group_id="123456")
        with mock.patch.object(
            mod, "_request_conversion", return_value=(True, "HTTP 200")
        ):
            output = run_convert(plugin, event, "clash", "https://example.com/sub")
        self.assertIn("订阅转换成功", output[0])

        blocked = DummyEvent(admin=True, private=False, group_id="777777")
        output = run_convert(plugin, blocked, "clash", "https://example.com/sub")
        self.assertIn("仅允许私聊", output[0])

    def test_group_allowlist_ignored_when_group_usage_disabled(self):
        plugin = make_plugin(
            allow_group_usage=False, allowed_group_ids="123456"
        )
        event = DummyEvent(admin=True, private=False, group_id="123456")
        output = run_convert(plugin, event, "clash", "https://example.com/sub")
        self.assertIn("仅允许私聊", output[0])


class TestCommand(unittest.TestCase):
    def test_help(self):
        output = run_help(make_plugin(), DummyEvent())
        self.assertIn("/订阅转换", output[0])
        self.assertIn("default_format", output[0])

    def test_invalid_format(self):
        plugin = make_plugin()
        output = run_convert(plugin, DummyEvent(), "bad", "https://example.com/sub")
        self.assertIn("不支持的转换格式", output[0])

    def test_invalid_url(self):
        plugin = make_plugin()
        output = run_convert(plugin, DummyEvent(), "clash", "http://127.0.0.1/sub")
        self.assertIn("不允许", output[0])

    def test_private_url_allowed_when_configured(self):
        plugin = make_plugin(allow_private_subscription_hosts=True)
        with mock.patch.object(
            mod, "_request_conversion", return_value=(True, "HTTP 200")
        ):
            output = run_convert(plugin, DummyEvent(), "clash", "http://127.0.0.1/sub")
        self.assertIn("订阅转换成功", output[0])

    def test_missing_public_base_url(self):
        plugin = make_plugin(public_base_url="")
        output = run_convert(plugin, DummyEvent(), "clash", "https://example.com/sub")
        self.assertIn("尚未配置公网转换地址", output[0])

    def test_invalid_public_base_url(self):
        plugin = make_plugin(public_base_url="not-a-url")
        output = run_convert(plugin, DummyEvent(), "clash", "https://example.com/sub")
        self.assertIn("公网转换地址格式不正确", output[0])

    def test_missing_internal_base_url(self):
        plugin = make_plugin(internal_base_url="")
        output = run_convert(plugin, DummyEvent(), "clash", "https://example.com/sub")
        self.assertIn("未配置内部地址", output[0])

    def test_success(self):
        plugin = make_plugin()
        event = DummyEvent()
        with mock.patch.object(
            mod, "_request_conversion", return_value=(True, "HTTP 200")
        ) as request:
            output = run_convert(
                plugin, event, "clash", "https://example.com/sub?token=secret"
            )
        text = output[0]
        self.assertIn("订阅转换成功", text)
        self.assertIn("转换测试：成功（HTTP 200）", text)
        self.assertIn("https://sub.example.com/sub?", text)
        self.assertIn("target=clash", text)
        self.assertIn("scv=false", text)
        self.assertIn("emoji=true", text)
        self.assertIn("config=", text)
        self.assertNotIn("token=secret", text)
        self.assertEqual(request.call_count, 1)

    def test_verify_failure_does_not_return_link(self):
        plugin = make_plugin()
        with mock.patch.object(
            mod, "_request_conversion", return_value=(False, "SubConverter 返回 HTTP 502。")
        ):
            output = run_convert(plugin, DummyEvent(), "clash", "https://example.com/sub")
        text = output[0]
        self.assertIn("转换失败", text)
        self.assertIn("HTTP 502", text)
        self.assertNotIn("转换订阅地址：", text)
        self.assertNotIn("https://sub.example.com/sub?", text)

    def test_verify_skipped(self):
        plugin = make_plugin(verify_conversion=False)
        with mock.patch.object(mod, "_request_conversion") as request:
            output = run_convert(plugin, DummyEvent(), "clash", "https://example.com/sub")
        text = output[0]
        self.assertIn("订阅转换成功", text)
        self.assertIn("转换测试：已跳过", text)
        request.assert_not_called()

    def test_failure_redacts_source_url(self):
        plugin = make_plugin()
        source = "https://example.com/sub?token=supersecret"
        with mock.patch.object(
            mod, "_request_conversion", return_value=(False, f"bad upstream {source}")
        ):
            output = run_convert(plugin, DummyEvent(), "clash", source)
        self.assertNotIn("supersecret", output[0])
        self.assertIn("订阅地址已隐藏", output[0])

    def test_format_optional_uses_default_format(self):
        plugin = make_plugin(default_format="singbox")
        with mock.patch.object(
            mod, "_request_conversion", return_value=(True, "HTTP 200")
        ):
            output = run_convert(
                plugin, DummyEvent(), "https://example.com/sub?token=abc", ""
            )
        self.assertIn("目标格式：sing-box", output[0])
        self.assertIn("target=singbox", output[0])

    def test_empty_format_uses_default_format(self):
        plugin = make_plugin(default_format="surge")
        with mock.patch.object(
            mod, "_request_conversion", return_value=(True, "HTTP 200")
        ):
            output = run_convert(plugin, DummyEvent(), "", "https://example.com/sub")
        self.assertIn("目标格式：Surge", output[0])
        self.assertIn("target=surge", output[0])

    def test_mihomo_alias(self):
        plugin = make_plugin()
        with mock.patch.object(
            mod, "_request_conversion", return_value=(True, "HTTP 200")
        ):
            output = run_convert(plugin, DummyEvent(), "mihomo", "https://example.com/sub")
        self.assertIn("target=clash", output[0])

    def test_missing_url(self):
        plugin = make_plugin()
        output = run_convert(plugin, DummyEvent(), "clash", "")
        self.assertIn("不能为空", output[0])

    def test_oversized_url(self):
        plugin = make_plugin(max_subscription_url_length=30)
        output = run_convert(
            plugin, DummyEvent(), "clash", "https://example.com/" + "a" * 50
        )
        self.assertIn("长度不能超过", output[0])


class TestRequestConversion(unittest.TestCase):
    class FakeResponse:
        def __init__(self, status=200, body=b"proxies: []"):
            self.status = status
            self._body = body

        def read(self, size=4096):
            return self._body[:size]

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def test_success(self):
        with mock.patch.object(
            mod.urllib.request, "urlopen", return_value=self.FakeResponse()
        ):
            ok, detail = mod._request_conversion("https://sub.example.com/sub", 5)
        self.assertTrue(ok)
        self.assertEqual(detail, "HTTP 200")

    def test_error_body(self):
        with mock.patch.object(
            mod.urllib.request,
            "urlopen",
            return_value=self.FakeResponse(body=b"error: bad subscription"),
        ):
            ok, detail = mod._request_conversion("https://sub.example.com/sub", 5)
        self.assertFalse(ok)
        self.assertIn("返回错误信息", detail)

    def test_empty_body(self):
        with mock.patch.object(
            mod.urllib.request, "urlopen", return_value=self.FakeResponse(body=b"")
        ):
            ok, detail = mod._request_conversion("https://sub.example.com/sub", 5)
        self.assertFalse(ok)
        self.assertIn("空内容", detail)

    def test_http_error(self):
        err = mod.urllib.error.HTTPError(
            "https://sub.example.com/sub", 502, "Bad Gateway", {}, None
        )
        with mock.patch.object(mod.urllib.request, "urlopen", side_effect=err):
            ok, detail = mod._request_conversion("https://sub.example.com/sub", 5)
        self.assertFalse(ok)
        self.assertIn("HTTP 502", detail)

    def test_connection_error(self):
        err = mod.urllib.error.URLError("connection refused")
        with mock.patch.object(mod.urllib.request, "urlopen", side_effect=err):
            ok, detail = mod._request_conversion("https://sub.example.com/sub", 5)
        self.assertFalse(ok)
        self.assertIn("无法连接", detail)


if __name__ == "__main__":
    unittest.main()
