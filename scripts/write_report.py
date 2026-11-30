"""Write a Chinese evaluation report from the archived canonical trial."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
run = ROOT / "artifacts/model-trial"
m = json.loads((run / "metrics.json").read_text())
e = json.loads((run / "evidence.json").read_text())
trial = json.loads((run / "harbor-trial-result.json").read_text())
traj = json.loads((run / "agent/trajectory.json").read_text())
agent = traj["agent"]
final = e["snapshots"][-1]["state"]
passed = "完整还原成功" if m["reward"] == 1.0 else "在预算内未完成还原"
first = (
    f"第 {m['first_manual_turn_call']} 次调用，启动后 {m['first_manual_turn_seconds']:.1f} 秒"
    if m["first_manual_turn_call"]
    else "本次没有发生有效转层"
)
rows = "\n".join(f"| `{name}` | {n} |" for name, n in m["tool_histogram"].items())
report = f"""# 模型实机评测报告

## 实测结论

{agent["name"]} {agent["version"]} + {agent["model_name"]} 通过通用 GUI MCP 自主试玩原版 Unity 魔方，**{passed}**。可信 Verifier 最终得分 **{m["reward"]:.1f}**，原生完成检测为 `{m["native_solved"]}`，最后游戏状态为 `{m["native_final_state"]}`。

这是一次固定打乱种子的完整 Trial，不能据此估计跨种子或跨游戏成功率。没有使用 Oracle 代替模型操作：本次证据 `oracle_used={str(e["oracle_used"]).lower()}`。模型轨迹与截图保存在同一归档目录中。

## 运行条件与结果

| 项目 | 实测值 |
|---|---|
| Harbor | 0.27.0 / task schema 1.4 |
| Harness | {agent["name"]} {agent["version"]} |
| 多模态模型 | {agent["model_name"]} |
| 浏览器 | Chromium 145.0.7632.0 / Playwright 1.58.0 |
| 渲染 | 无头 Chromium + SwiftShader，无 GPU |
| 视口 | 1024 × 768，deviceScaleFactor=1 |
| Agent 预算 | 600 秒，120 次合法 GUI 调用 |
| 实际 GUI 调用 | {m["valid_gui_calls"]} |
| 原生实际转层 | {m["actual_manual_turns"]} |
| 首次原生转层 | {first} |
| 运行时总墙钟时间 | {m["runtime_seconds"]:.2f} 秒（含启动和结算） |
| 打乱种子 | 20261130，原生默认 36 次打乱转层 |
| Runtime errors | {len(m["runtime_errors"])} |
| 音频警告 | {len(m["runtime_warnings"])} |
| Harbor exception | `{trial.get("exception_info")}` |
| Trial ID | `{m["trial_id"]}` |

Agent 的执行开始与结束时间由 Harbor 原始结果记录；墙钟时间和游戏原生计时含义不同。模型 API 联网，游戏容器断公网。源码、状态与判分文件不向 Agent 暴露。

## 动作与能力分析

| GUI 工具 | 次数 |
|---|---:|
{rows}

首次有效转层出现在{first}。此前的观测和视角探索说明，3D 游戏除了识别颜色，还需要发现原生控制方式并把屏幕位置映射到转层动作。该游戏的实际控制是点击贴片，再点击出现的方向箭头；连续拖拽也能用于视角探索。MCP 保持通用 GUI 原语，工具中没有魔方求解器、内部状态读取或游戏专用转层 API。

本次共记录 {m["actual_manual_turns"]} 次真实原生转层，而不仅是指针调用。观察到的动作和效果可通过[逐步时间线](../artifacts/model-trial/timeline.md)、[完整轨迹](../artifacts/model-trial/agent/trajectory.json)及[完整实机视频](../artifacts/model-trial/gameplay.webm)核对。视频保留模型思考期间的原始等待，未以 Oracle 或离线脚本替换任何模型操作。

{("最终原生状态确认六组颜色均满足完成条件；模型通过了本局固定种子的任务。" if m["reward"] == 1.0 else "最终仍未满足原生完成条件。仅凭这一局不能将失败唯一归因于颜色识别、空间记忆或规划；需要结合逐步画面并增加重复种子实验来区分原因。")}

## Verifier 验收与故障语义

| 检查 | 结果 |
|---|---|
| 完整 Harbor 零操作 Trial | 0.0，零异常 |
| 容器零进展基线 | 0.0 |
| 同镜像私有 Oracle | 1.0，36 次真实逆向转层 |
| MCP 图片返回 / 非法参数 / 重连 | 通过 |
| Agent 读取状态或修改 reward | 权限拒绝 |
| 游戏访问公网 IP | 容器网络拒绝 |
| 缺失证据 / NaN / 浏览器崩溃 / 原生结果不一致 | 显式错误，不输出伪零分 |
| 菜单 / 初始复原态 / 新 epoch | 无历史进展继承 |
| 操作预算耗尽后结算 | 状态保留，正常结算 |
| 浮点边界 | 原生 FloorToInt；0.99999994 与 1.0 边界回归通过 |

集成时曾发现复刻将原生 floor 误写为四舍五入，交叉校验按设计拒绝赋分。已根据原始 asm.js 的 `E=global.Math.floor` 修正，并增加回归测试；该次未计分记录单独归档于 `integration-regression`。本报告只使用修复后重新运行的 canonical Trial。判分故障时也会保留视频、动作和证据，便于定位。

## 复现与交付索引

- [整体架构、离线资产、MCP 与防作弊设计](../README.md)
- [可直接执行的复现命令](reproduction.md)
- [原生方法定位和补丁说明](native-verifier.md)
- [模型分数](../artifacts/model-trial/reward.txt)、[判分解释](../artifacts/model-trial/result.json)、[状态证据](../artifacts/model-trial/evidence.json)
- [原生最后画面](../artifacts/model-trial/final.png)、[Harbor Trial 原始结果](../artifacts/model-trial/harbor-trial-result.json)

未实现第二款游戏适配，也未将原始录像剪成无空闲帧版本。可扩展造题方案已在 README 给出；这些选做方向与已完成的必做项分开说明。
"""
(ROOT / "docs/evaluation.md").write_text(report)
print(ROOT / "docs/evaluation.md")
