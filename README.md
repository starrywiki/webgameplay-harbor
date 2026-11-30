# WebGamePlay Harbor: Rubik's Cube 3D

将 Y8 原版 Unity WebGL 魔方离线封装为 Harbor Task，使用通用 GUI MCP 驱动真实多模态 Coding Agent，并以原生游戏状态进行程序化判分。

## 架构与信任边界

```mermaid
flowchart LR
  H[Harbor host] --> A[main: Codex / agent UID 1001]
  A -->|9 个 GUI MCP 工具 / 图片| B[game: MCP + Chromium]
  B -->|仅回环地址| G[本地 Unity 原版游戏资产]
  B --> E[私有证据卷: 原生状态 / 动作 / 视频]
  H -->|结束后以 root 运行| V[tests/test.sh]
  E -->|私有 Unix socket: finalize| V
  V --> R["/logs/verifier/reward.txt"]
```

Agent 容器与游戏容器分开。游戏只加入 Docker `internal: true` 网络，无公网默认路由；Agent 所在网络保留模型服务访问。游戏静态服务仅监听游戏容器的 127.0.0.1:8765。MCP 端口只返回 GUI 图片和操作结果，没有文件读取、DOM、evaluate、状态导出、调试协议或任意 URL 接口。

Agent 使用普通用户，无 sudo，无 Docker socket，禁止获取新权限。可信卷仅 root 可访问，在 main 中只读挂载；判分输出目录 root:root / 0700。宿主、容器编排器、浏览器/MCP 进程和 Verifier 属于可信计算基。该方案不声称防御宿主 root 或容器逃逸。原始游戏源码不能被试玩 Agent 读取。

## 快速复现

依赖：Docker Desktop/Engine + Compose v2、Python 3.12+、uv。构建安装依赖需要网络；Trial 游戏运行不需要公网。首次镜像下载较大，无须 GPU。

```bash
./scripts/bootstrap.sh
./scripts/build.sh
./scripts/self-test.sh
./scripts/oracle-test.sh
./scripts/run-model.sh
```

模型运行脚本调用：

```bash
CODEX_FORCE_AUTH_JSON=1 .venv/bin/harbor run \
  -p tasks/y8-rubiks-cube-3d -a codex -m openai/gpt-6.1-sol \
  --ak version=0.164.0 --ak web_search=disabled --effort medium \
  --jobs-dir jobs --job-name model-trial
```

凭据由 Harbor 从操作者已有的 Codex 登录中解析，不存入仓库、镜像或游戏容器。也可按 Harbor 认证配置使用自己的 API Key。模型 ID 是否可用取决于操作者账号。任务配置固定 Harbor 0.27.0 / schema 1.4，Codex CLI 0.164.0；GUI 运行时使用 MCP SDK 1.26.0、Playwright 1.58.0 / Chromium 145.0.7632.0，传递依赖见 runtime/requirements.lock。

每个 Trial 创建新的游戏容器、浏览器 Context 和私有卷。没有浏览器缓存、localStorage、IndexedDB、Unity PlayerPrefs 跨 Trial 共享。没有 `container_name` 固定命名，不同 Compose project 的 Trial 互相隔离。

## 离线资产与改造

- 原始页面：https://www.y8.com/games/rubik_s_cube_3d
- 真正入口：https://game317361.konggames.com/gamez/0031/7361/live/index.html?key=y8&value=default
- 原始 15 个文件保留在 `environment/vendor/original/`；来源、原始/改造 SHA-256 见 `environment/assets-manifest.json`。
- `scripts/fetch_assets.py` 可重新抓取并验证固定哈希；`scripts/prepare_assets.py` 可确定性重建离线目录。
- 入口页面不加载 Y8 外层广告/统计页面；本地资源白名单和关闭 popup 是额外防线，Docker 网络断公网才是运行层保证。
- 保留第三方游戏原始归属；自写的评测基础设施与第三方资产分开标识。题目 PDF、个人简历、账号凭据均不包含在提交仓库中。

详见 [原生逻辑与补丁说明](docs/native-verifier.md)。

## GUI MCP 与工程权衡

| 工具 | 主要参数 | 行为 |
|---|---|---|
| screenshot | 无 | 开局即可获得当前画面 |
| click | x/y/button/duration_ms | 坐标点击并保持指定时间 |
| move | x/y | 移动指针 |
| drag | points/duration_ms/button | 2–64 点连续路径，分段插值、保持按键 |
| scroll | dx/dy | 滚轮 |
| key_press | keys | 单键或游戏组合键 |
| key_down / key_up | key | 按住与释放 |
| wait | duration_ms | 推进真实时间并截图 |

视口固定 1024×768、deviceScaleFactor=1。每次合法调用都返回 MCP ImageContent，不要求模型访问截图路径。动作完成后等待 400ms 再采样；长动画可通过 wait 等待。单次 wait/drag 上限 5 秒、click 上限 2 秒、总预算 120 次合法调用、Agent 600 秒。使用单动作调用，便于精确归因；drag 自身包含细粒度路径批处理。

游戏在模型思考时正常运行，完整记录墙钟时间。未引入暂停/虚拟时钟，因此模型延迟影响原生计时，属于公开评测条件。对于实时动作游戏，应在相同 Schema 下增加服务端固定步进策略并单独报告其公平性。

非法坐标、非有限数、超长路径和浏览器快捷键返回工具错误，不重建浏览器。MCP 连接和游戏生命周期分离，客户端断开重连不丢局面。达到预算后拒绝新动作，保留状态供结算。按住的键在结算时释放。真实 GUI 操作有效性的证据来自运行时记录的实际转层，而不是仅统计工具调用数量。

## Verifier 与双端自检

只设置 0/1 二值分。满分需要：当前 3×3 局在打乱结束后曾被确认未完成，随后发生至少一次真实用户转层，最终六个色组都满足原生还原条件，状态为 playing/complete 且没有动画进行中。菜单初始的复原魔方、未开局、切换到 2×2、重开后停留初始画面都不能直接得分。重建的魔方使用独立 epoch，上一局进展不继承。

独立 Python 复刻 `CubeRubik.TestWinOne` / `TestWin`，从每个同色组贴片坐标计算平面一致性，并与原生结果交叉校验。每组必须有 size² 个贴片，禁止空证据“获胜”。不使用 VLM 评分。

正常未完成输出 `0.0` 并正常退出。浏览器崩溃、证据损坏、原生/复刻结果不一致、私有 socket 不可用等情况，移除旧 reward、非零退出并写 error.txt，绝不以 0 分掩盖故障。Agent 超时仅停止 Agent，游戏服务继续存活，Verifier 冻结动作、等待当前转层结束后结算。

主机开发自检存于 `artifacts/self-tests/`；与正式 Trial 同镜像的容器零分、MCP 与隔离验收存于 `artifacts/container-tests/`，容器正向 Oracle 存于 `artifacts/container-oracle/`，完整 Harbor 零操作 Trial 存于 `artifacts/harbor-zero/`。Oracle 通过原生转层函数逐步逆转真实打乱序列，不直接改胜利标志；Oracle 模式显式标记，生产判分器拒绝将其当作模型证据。

## 模型试玩结果

正式实测：**Codex 0.164.0 + gpt-6.1-sol 得分 1.0，Harbor 零异常**。本局共 110 次 GUI 调用、39 次实际转层，运行时总墙钟 451.21 秒。完整录像、轨迹和判分证据见 [模型运行归档](artifacts/model-trial/)，分析见 [实测报告](docs/evaluation.md)。同次运行的证据保持在一起，Oracle 与模型试玩分开。

## 批量造题扩展方案

筛选游戏时优先选可离线封装、允许稳定重置、有可定位规则状态、GUI 交互必要且运行负担适中的单人游戏。资产获取、浏览器/MCP、证据日志、录像和 Harbor 模板保持共享；每款游戏只实现状态采集适配器与独立 Verifier。

Canvas/Three.js 可在受保护的更新循环记录对象状态；Unity WebGL 需要固定构建版本、元数据/符号映射与运行时只读采集；更换构建必须重新定位并通过双端自检。统一要求“菜单零分、Oracle 满分、故障报错、Agent 越权失败、断网可运行”。

难度由关卡、棋盘尺寸、打乱步数与 held-out seeds 控制，记录每个难度的状态摘要和预算。跨游戏保持相同 GUI 工具 Schema。用禁用截图、打乱图片与正常截图的对照实验检查视觉输入是否必要，排除只靠键盘序列或元信息即可完成的退化任务。先做数款人工审查的适配，再半自动扩展资产清单、模板和验收矩阵；不把自动生成的 Verifier 未经 Oracle 校验就纳入评测集。
