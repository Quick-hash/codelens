"""External-repository evaluation datasets (requests, Flask).

These cases measure retrieval on well-known third-party codebases that
CodeLens was not developed against, so the benchmark cannot overfit to
CodeLens's own layout. Each dataset is pinned to a specific upstream
commit; reproduce with:

    git clone https://github.com/psf/requests && git -C requests checkout <sha>
    codelens eval requests --top-k 5

The eval runner auto-selects the dataset whose expected files best match
the indexed repository (see ``select_dataset`` in runner.py).
"""

from __future__ import annotations

from codelens.eval.dataset import EvalCase

PINNED_REVISIONS: dict[str, dict[str, str]] = {
    "requests": {
        "url": "https://github.com/psf/requests",
        "sha": "3c7baaa05ab4aa49cc819ce3a819d260de19c157",
        "date": "2026-10-26",
    },
    "flask": {
        "url": "https://github.com/pallets/flask",
        "sha": "49943b5a94413a530761350f04e896f76e8d620e",
        "date": "2026-10-30",
    },
}

REQUESTS_EVAL_CASES: tuple[EvalCase, ...] = (
    EvalCase(
        "req_01",
        "How does requests.get() delegate to the generic request() function and create a Session?",
        ("src/requests/api.py", "src/requests/sessions.py"),
        "api_entry",
    ),
    EvalCase(
        "req_02",
        "Session.request 如何合并会话级与请求级参数（merge_setting）并构造 Request 对象？",
        ("src/requests/sessions.py",),
        "session_flow",
    ),
    EvalCase(
        "req_03",
        "How does PreparedRequest.prepare() assemble URL, headers, body, auth, and cookies?",
        ("src/requests/models.py",),
        "request_preparation",
    ),
    EvalCase(
        "req_04",
        "prepare_body 如何处理 json、data、files 三种请求体并设置 Content-Type 与 Content-Length？",
        ("src/requests/models.py",),
        "request_preparation",
    ),
    EvalCase(
        "req_05",
        "How does Session.send() dispatch a PreparedRequest through adapters and handle redirects?",
        ("src/requests/sessions.py", "src/requests/adapters.py"),
        "session_flow",
    ),
    EvalCase(
        "req_06",
        "resolve_redirects 如何处理重定向链，以及 rebuild_method 与 rebuild_auth 如何改写请求？",
        ("src/requests/sessions.py",),
        "redirects",
    ),
    EvalCase(
        "req_07",
        "How does HTTPAdapter.send() issue the urllib3 request and convert the response via build_response?",
        ("src/requests/adapters.py",),
        "transport",
    ),
    EvalCase(
        "req_08",
        "HTTPAdapter.cert_verify 如何校验 CA 证书并处理 verify 参数的三种取值？",
        ("src/requests/adapters.py",),
        "transport",
    ),
    EvalCase(
        "req_09",
        "How does HTTPDigestAuth compute the digest response and handle 401 challenges?",
        ("src/requests/auth.py",),
        "auth",
    ),
    EvalCase(
        "req_10",
        "HTTPBasicAuth 如何生成 Authorization 请求头？",
        ("src/requests/auth.py",),
        "auth",
    ),
    EvalCase(
        "req_11",
        "How does RequestsCookieJar extract cookies from responses and build the Cookie header?",
        ("src/requests/cookies.py",),
        "cookies",
    ),
    EvalCase(
        "req_12",
        "Response 如何实现流式读取 iter_content 与文本解码？",
        ("src/requests/models.py",),
        "response",
    ),
    EvalCase(
        "req_13",
        "How does CaseInsensitiveDict normalize header keys for case-insensitive lookup?",
        ("src/requests/structures.py",),
        "data_structures",
    ),
    EvalCase(
        "req_14",
        "ConnectTimeout 为什么同时继承 ConnectionError 与 Timeout，异常层级如何组织？",
        ("src/requests/exceptions.py",),
        "errors",
    ),
    EvalCase(
        "req_15",
        "How does merge_hooks combine session-level and request-level hooks, and how does dispatch_hook invoke them?",
        ("src/requests/sessions.py", "src/requests/hooks.py"),
        "hooks",
    ),
    EvalCase(
        "req_16",
        "get_netrc_auth 如何从 .netrc 文件读取认证信息？",
        ("src/requests/utils.py",),
        "auth",
    ),
    EvalCase(
        "req_17",
        "How does Session.mount() register adapters by URL prefix and get_adapter() select one?",
        ("src/requests/sessions.py",),
        "session_flow",
    ),
    EvalCase(
        "req_18",
        "PreparedRequest.prepare_url 如何规范化 URL 并处理国际化域名编码？",
        ("src/requests/models.py",),
        "request_preparation",
    ),
    EvalCase(
        "req_19",
        "How does Response.raise_for_status() decide whether to raise HTTPError?",
        ("src/requests/models.py", "src/requests/exceptions.py"),
        "response",
    ),
    EvalCase(
        "req_20",
        "utils.super_len 如何计算不同类型请求体的长度？",
        ("src/requests/utils.py",),
        "utilities",
    ),
)

FLASK_EVAL_CASES: tuple[EvalCase, ...] = (
    EvalCase(
        "flk_01",
        "How does Flask.wsgi_app() push the request context and dispatch to full_dispatch_request?",
        ("src/flask/app.py", "src/flask/ctx.py"),
        "request_lifecycle",
    ),
    EvalCase(
        "flk_02",
        "full_dispatch_request 如何依次执行 before_request、视图分发与 after_request？",
        ("src/flask/app.py",),
        "request_lifecycle",
    ),
    EvalCase(
        "flk_03",
        "How does the route() decorator register a view function as a URL rule via add_url_rule?",
        ("src/flask/sansio/scaffold.py", "src/flask/sansio/app.py"),
        "routing",
    ),
    EvalCase(
        "flk_04",
        "Blueprint 如何延迟记录路由操作，并在 register_blueprint 时合并到应用？",
        ("src/flask/sansio/blueprints.py", "src/flask/sansio/app.py"),
        "blueprints",
    ),
    EvalCase(
        "flk_05",
        "How do AppContext and RequestContext push and pop using contextvars?",
        ("src/flask/ctx.py",),
        "contexts",
    ),
    EvalCase(
        "flk_06",
        "current_app、request、g 等全局代理如何在 globals.py 中通过 __getattr__ 懒加载？",
        ("src/flask/globals.py",),
        "contexts",
    ),
    EvalCase(
        "flk_07",
        "How does SecureCookieSessionInterface serialize and sign session cookies?",
        ("src/flask/sessions.py",),
        "sessions",
    ),
    EvalCase(
        "flk_08",
        "Config.from_object 与 from_pyfile 如何加载配置？",
        ("src/flask/config.py",),
        "config",
    ),
    EvalCase(
        "flk_09",
        "How does render_template() select a template via DispatchingJinjaLoader and render it?",
        ("src/flask/templating.py",),
        "templating",
    ),
    EvalCase(
        "flk_10",
        "url_for 如何根据 endpoint 构建 URL 并处理蓝图名称前缀？",
        ("src/flask/helpers.py",),
        "routing",
    ),
    EvalCase(
        "flk_11",
        "How does MethodView dispatch requests to per-method handler functions?",
        ("src/flask/views.py",),
        "views",
    ),
    EvalCase(
        "flk_12",
        "wrappers.Request 的 max_content_length 如何回退到应用配置 MAX_CONTENT_LENGTH？",
        ("src/flask/wrappers.py",),
        "wrappers",
    ),
    EvalCase(
        "flk_13",
        "How does Flask.run() start the Werkzeug development server?",
        ("src/flask/app.py",),
        "server",
    ),
    EvalCase(
        "flk_14",
        "cli.locate_app 如何根据 FLASK_APP 环境变量定位应用实例？",
        ("src/flask/cli.py",),
        "cli",
    ),
    EvalCase(
        "flk_15",
        "How does Scaffold.before_request / after_request register request lifecycle hooks?",
        ("src/flask/sansio/scaffold.py",),
        "request_lifecycle",
    ),
    EvalCase(
        "flk_16",
        "signals.py 如何定义请求相关信号，这些信号在请求分发时在哪里被发送？",
        ("src/flask/signals.py", "src/flask/app.py"),
        "signals",
    ),
    EvalCase(
        "flk_17",
        "How does handle_http_exception() route 404/405 errors to registered error handlers?",
        ("src/flask/app.py",),
        "errors",
    ),
    EvalCase(
        "flk_18",
        "testing.FlaskClient 如何模拟请求并在多次请求间保持 cookie？",
        ("src/flask/testing.py",),
        "testing",
    ),
    EvalCase(
        "flk_19",
        "How does _AppCtxGlobals (the g object) store per-application-context data?",
        ("src/flask/ctx.py",),
        "contexts",
    ),
    EvalCase(
        "flk_20",
        "json/provider.py 的 DefaultJSONProvider 如何实现默认 JSON 序列化与反序列化？",
        ("src/flask/json/provider.py",),
        "json",
    ),
)

EXTERNAL_DATASETS: dict[str, tuple[EvalCase, ...]] = {
    "requests": REQUESTS_EVAL_CASES,
    "flask": FLASK_EVAL_CASES,
}
