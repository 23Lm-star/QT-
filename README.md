# QT 云盘聊天系统

基于 Qt Widgets（桌面界面）、C++11 和自定义 TCP 二进制协议的云盘聊天系统。桌面端和网页端共用服务端与账号体系。

- 云盘支持目录和文件管理、秒传、去重、断点续传、多文件传输与文件分享。
- 聊天支持好友、私聊、群聊、已读状态与群文件。桌面客户端将聊天记录保存到本机 SQLite 数据库。
- 服务端使用 MySQL 存储业务数据，使用 Redis 管理会话和验证码。桌面客户端支持 TLS（传输层安全协议）。

## 环境与配置

| 项目 | 当前约束 |
|---|---|
| 平台与编译 | Windows；Qt 5.14.2 `mingw73_64`；MinGW 7.3.0 64 位；C++11 |
| Qt 安装 | `C:/Qt/5.14.2/mingw73_64`，使用该目录的 qmake，避免误用其他软件附带版本 |
| 编译器 | `C:/Qt/Tools/mingw730_64` |
| 数据库 | MySQL，需安装 Qt QMYSQL（MySQL 驱动）及位数匹配的客户端 DLL |
| 会话与验证码 | Redis，默认连接本机的 6379 端口。通过 `CLOUDDISK_REDIS_URL` 可指定地址 |
| 测试运行时 | `py -3.13 -X utf8`；部分套件还需要 MinGW g++ |
| 运行目录 | Release（发布配置）程序位于 `dist/`，服务端和客户端均从该目录启动 |

先复制 `Server/connect.config.template` 为 `Server/connect.config`，填写监听地址、端口、文件根、数据库主机、端口、库名、用户、密码，共 8 行。复制 `Client/connect.config.template` 为 `Client/connect.config`，填写服务端地址、端口、本地文件根，共 3 行。

当前两端从 `:/connect.config`（Qt 编译资源）读取配置，文件须使用 CRLF（回车换行）。修改后重新构建。客户端文件根与服务端存储根应分开，防止下载文件与源文件重名。

## 构建、部署与启动

最短构建路径：Qt Creator 分别打开 `Server/Server.pro` 和 `Client/Client.pro`，选择 Desktop Qt 5.14.2 MinGW 64-bit 套件，构建 Release。两个 `.pro` 已配置 Release 输出到 `dist/`；Debug（调试配置）产物保留在构建目录。

以下 PowerShell 命令从项目根目录运行，使用独立构建子目录。

```powershell
$projectRoot = (Get-Location).Path # 项目根目录
$env:Path = 'C:\Qt\5.14.2\mingw73_64\bin;C:\Qt\Tools\mingw730_64\bin;C:\Qt\Tools\mingw730_64\libexec\gcc\x86_64-w64-mingw32\7.3.0;' + $env:Path
foreach ($projectName in @('Server', 'Client')) { # 项目名称，先服务端后客户端
    $buildPath = Join-Path $projectRoot "build/four-file-$projectName-release" # 独立构建目录
    New-Item -ItemType Directory -Force $buildPath | Out-Null
    Push-Location $buildPath
    try {
        & 'C:/Qt/5.14.2/mingw73_64/bin/qmake.exe' (Join-Path $projectRoot "$projectName/$projectName.pro") 'CONFIG+=release' 'CONFIG-=debug'
        if ($LASTEXITCODE -ne 0) { throw 'qmake 失败，停止构建' }
        & 'C:/Qt/Tools/mingw730_64/bin/mingw32-make.exe' -j4
        if ($LASTEXITCODE -ne 0) { throw '编译失败，停止构建' }
    } finally { Pop-Location }
}
```

部署前关闭本项目正在运行的程序，避免 Windows 文件锁。使用同一 Qt 安装中的 `windeployqt.exe --release dist/Server.exe` 与 `windeployqt.exe --release dist/Client.exe` 部署运行库，并核对 QMYSQL 驱动与 MySQL 客户端 DLL 的兼容性。

初始化数据库仅用于新建的隔离开发/测试库：`project-docs/init_test_data.sql` 提供 `user_info`、`login_record`、`friend` 及测试数据；扩展结构使用 `Server/migrate_*.sql`、`Server/share_link.sql` 等既有脚本。执行前核对目标库、已应用迁移和对应回滚，不能把所有迁移及回滚批量执行。已有真实数据的数据库不重灌测试种子。

分别在两个终端执行：

```powershell
Set-Location .\dist
.\Server.exe
```

```powershell
Set-Location .\dist
.\Client.exe
```

最短体验：服务端正常监听 → 客户端注册并登录 → 上传并下载文件 → 两个账号互加好友并发送私聊 → 创建群并邀请另一账号 → 群文本/群文件 → 创建、领取和续期应用内分享链接。账号注销会删除账户，不作为初次体验的必要步骤。

### 网页端

浏览器经 WebSocket 到 TCP 网关连接服务端，支持登录、云盘传输、好友与群聊、群文件及分享。下载在浏览器内存中聚合，传输完成后保存。

先启动服务端（见上），再分别启动网关与前端。网关默认连 `127.0.0.1:5000`、监听 `8080`：

```powershell
# 生产形态：构建前端并由网关同源托管（含 /ws）
npm --prefix web/frontend install
npm --prefix web/frontend run build
npm --prefix web/gateway install
npm --prefix web/gateway start        # 打开 http://127.0.0.1:8080/
```

```powershell
# 开发形态：Vite dev server 热更新，/ws 反代到网关
npm --prefix web/gateway start        # 网关 :8080
npm --prefix web/frontend run dev     # 打开 http://127.0.0.1:5173/
```

网关可用环境变量覆盖：`GATEWAY_PORT`、`GATEWAY_TARGET_HOST/PORT`、`GATEWAY_STATIC_DIR`。多端登录沿用唯一有效登录：同一账号桌面与网页会互踢。公网访问需经内网穿透（如 Cloudflare Tunnel）终止 TLS 后暴露网关端口。

## 验证入口

运行回归测试前，完成构建与运行库部署，准备隔离的 MySQL 测试库、Redis、配置和所需迁移（含 `Server/migrate_friend_req_001.sql`），确保 TCP 5000 端口可用。套件会创建或修改测试用户和文件，只能在隔离环境中串行运行。

直连测试与网页端端到端测试需要设置 `CLOUDDISK_CAPTCHA_TEXT_FOR_TESTS=1`，使服务端返回测试所需的文本验证码。生产或公网部署须关闭该变量。

使用 `py -3.13 -X utf8 project-docs/evidence/run_all.py` 串行运行全量回归。用 `--only <关键字>` 运行子集。各套件的退出码、耗时与汇总写入 `build/full-regression/<时间戳>/`。也可用同一 Python 版本运行下表的单独入口。

| 验证范围 | 入口文件 |
|---|---|
| 会话身份与授权 | `project-docs/evidence/REQ-EXT-SEC-001/verify.py` |
| 跨用户授权回归 | `project-docs/evidence/REQ-EXT-FILE-001/sec001_regression.py` |
| 文件条目操作 | `project-docs/evidence/REQ-EXT-FILE-001/entry_ops_e2e.py` |
| 文件去重 | `project-docs/evidence/REQ-EXT-FILE-001/dedup_e2e.py` |
| 跨目录文件操作 | `project-docs/evidence/REQ-EXT-FILE-001/cross_tree_e2e.py` |
| 文件秒传 | `project-docs/evidence/REQ-EXT-FILE-002/fastupload_e2e.py` |
| 群文本与权限 | `project-docs/evidence/REQ-EXT-GROUP-002/verify.py` |
| 群文件 | `project-docs/evidence/REQ-EXT-GROUP-003/groupfile_e2e.py` |
| 群阅读游标 | `project-docs/evidence/REQ-EXT-GROUP-004/verify.py` |
| 文件逻辑路径与授权 | `project-docs/evidence/REQ-EXT-SEC-002/verify.py` |
| 唯一有效登录 | `project-docs/evidence/REQ-EXT-SESSION-001/unique_login_e2e.py` |
| 多任务并行传输 | `project-docs/evidence/REQ-EXT-TRANSFER-001/parallel_e2e.py` |
| 下载暂停/取消/继续 | `project-docs/evidence/REQ-EXT-TRANSFER-002/verify.py` |
| 上传连续性与吞吐 | `project-docs/evidence/REQ-EXT-TRANSFER-003/verify.py` |
| 服务端复算异步化（REQ-EXT-PERF-002，含 256MiB 响应性探针） | `project-docs/evidence/REQ-EXT-PERF-002/perf002_e2e.py` |
| 分享链接生命周期 | `project-docs/evidence/REQ-EXT-SHARE-001/verify.py` |
| 本地消息存储层（无网络无数据库，g++ 编译产品源码断言） | `project-docs/evidence/REQ-CLI-MSGSTORE-001/verify.py` |
| 私聊 16 入库应答与离线补发 | `project-docs/evidence/REQ-CLI-MSGSTORE-001/chat16_e2e.py` |
| 群+私聊完整功能场景回归（协议层） | `project-docs/evidence/REQ-CLI-MSGSTORE-001/scenario_e2e.py` |
| 私聊正文边界（无网络无数据库，g++ 编译 `Server/protocol.cpp` 断言 + 两端一致性） | `project-docs/evidence/REQ-CLI-MSGBND-001/verify.py` |
| 私聊超长/畸形报文与进程存活（需先执行 `Server/migrate_msgbnd_001_widen_msg.sql`） | `project-docs/evidence/REQ-CLI-MSGBND-001/boundary_e2e.py` |
| 服务端 TLS 端口（需先运行 `Server/make_tls_certs.ps1` 生成 `dist/certs/`；含证书缺失降级用例） | `project-docs/evidence/REQ-EXT-TLS-001/tls_e2e.py` |
| 明文/TLS 下载吞吐对比（同上前置） | `project-docs/evidence/REQ-EXT-TLS-001/tls_throughput.py` |
| 链路明文可见性取证 TLS 二（同上前置，回环 tap dump + TLS 端口对照 + 单条记录篡改） | `project-docs/evidence/REQ-EXT-TLS-001/tls_no_plaintext_e2e.py` |
| 客户端 TLS 规则探针（无网络无数据库，g++ 编译 `Client/tlspinning.cpp` + 三个 Python TLS 桩） | `project-docs/evidence/REQ-EXT-TLS-001/verify.py` |
| 注销后同名重注册登录 | `project-docs/evidence/REQ-EXT-SESSION-001/relogoff_login_e2e.py` |
| 启动期在线态对账 | `project-docs/evidence/REQ-EXT-SESSION-001/reconcile_online_e2e.py` |
| 审计整改（投递/注销/好友/外链/文件一致性/验证码/秒传，REQ-AUDIT-001） | `project-docs/evidence/REQ-AUDIT-001/verify.py` |
| 用户/目录/聊天历史分页与低量列表截断（REQ-PAGE-FETCH-001；群截断用例在缺群迁移表环境自动 SKIP） | `project-docs/evidence/REQ-PAGE-FETCH-001/verify.py` |
| TLS 端口实时投递链路（REQ-PAGE-FETCH-001，需 `dist/certs/`；TLS 双连接双向 109 + 16 对照） | `project-docs/evidence/REQ-PAGE-FETCH-001/tls_delivery_check.py` |
| 用户搜索/结果总量上限/好友真分页（REQ-PAGE-FETCH-002；>1000 用户与 >1000 好友夹具自建自清） | `project-docs/evidence/REQ-PAGE-FETCH-002/verify.py` |

物理对象与临时上传回收测试入口为 `project-docs/evidence/REQ-EXT-RECLAIM-001/reclaim_e2e.py`。

人工验收重点：连接失败提示、重连后用户目录、下载分片丢失提示、客户端重启续传、群聊文字布局、白字背景可读性、分享失效后的三种操作。多数 Python 套件只驱动服务端，不能替代真实 `Client.exe` 的界面验收；群阅读游标另有头文件编译探针。

## 目录、数据流与限制

| 路径 | 职责 |
|---|---|
| `Client/` | Qt 桌面界面、协议收发、传输任务和本地快照 |
| `Server/` | TCP 会话与请求分发、鉴权、MySQL 访问、文件资产、回收及内存分配组件；含迁移与回滚 SQL |
| `web/` | REQ-WEB-001 网页端：`gateway/`（WebSocket↔TCP 透明网关，Node.js）+ `frontend/`（Vue 3 SPA，浏览器端实现 PDU 协议）+ `tests/`（网关/协议/登录 e2e） |
| `project-docs/evidence/` | 回归测试及辅助代码 |
| `project-docs/init_test_data.sql` | 数据库基础建表与测试种子 |
| `build/`、`build-*/`、`dist/` | 本机构建、部署及运行产物，继续忽略 |

数据流：界面操作 → 客户端协议封装 → TCP → 服务端会话鉴权和请求处理 → MySQL / 文件存储 → 应答、消息广播或传输确认 → 客户端更新。`file_object`（物理内容对象）与 `user_file`（用户逻辑条目）分离；群、分享和个人文件复用授权与文件资产边界。目录清单（23/24 列目录、58/59 移动目标目录）以 `user_file` 条目树为唯一数据来源，物理目录仅作路径校验与沙箱用途。内存管理含线程缓存、中央缓存、页缓存与基数树；数据库连接池采用 RAII（作用域管理资源）方式。

排查工具（REQ-AUDIT-FULL-001）：两端 PDU 报文日志默认开启——每帧按类型打印可读字段（方向、类型号+名称、长度，随后逐行字段：用户名/结果码/分页总数/路径/消息预览等；密码与验证码答案打码、心跳跳过、31/42 大块只记偏移与长度），同时输出终端与 `<exe目录>/logs/server-pdu.log`、`logs/client-pdu.log`（10MB 轮转保留 .1）。关闭或加细：`QT_LOGGING_RULES` 环境变量覆盖程序化规则（如 `xmu.net.pdu.debug=false`）。

兼容边界：服务端、桌面端和网页端应配套升级。单个数据库使用一个服务端实例。默认启用明文 TCP 5000 端口。部署证书后，服务端在主端口加 1 的端口提供 TLS，桌面客户端通过本机证书校验服务端。网页网关与后端的默认连接使用明文 TCP。

## 许可证

MIT，见 [LICENSE](LICENSE)。
