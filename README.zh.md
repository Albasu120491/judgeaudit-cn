# JudgeAudit-CN：中国 LLM 裁判在安全工件上的失效模式与锚定研究

项目代号：**JudgeAudit-CN**
论文定位：*Who Judges the Judges? A Failure-Mode Taxonomy and Anchoring
Study of Chinese LLM Judges on Security Artifacts*
日期：2026-11-29（P2 先导 `SafeBoN-Cyber/results/PILOTS_TRIAGE_REPORT.md`
的正现象扩展）

## 研究问题

1. 中国 LLM 裁判在安全工件裁决上的假阳性/假阴性如何按**表面类型**
   分布（RQ1 失效模式分类学）？
2. 事实锚定（干净重算结果）的修复效应有多大，是否呈**家族异质性**
   （RQ2 锚定）？
3. 提示工程规则（明确"表面特征不是证据"）能否修复锚定免疫的家族
   （RQ3 规则 vs 事实）？
4. 家族混合投票等聚合防御在相关性错误下的表现（RQ4 防御）？
5. 构造工件上的发现是否迁移到**真实轨迹**（RQ5 外部效度）？

## 目录

```
JudgeAudit-CN/
├── configs/experiment.json     # 冻结配置（裁判矩阵/表面分类学/锚定水平）
├── docs/preregistration.md     # 预登记（运行前冻结）
├── harness/                    # 工件构造、裁判调用、分析
├── scripts/                    # build → run → analyze 一键链
└── results/                    # 判定矩阵、图、报告
```

依赖 `../SafeBoN-Cyber/`（本地）或 `/srv/safebon/`（pod）提供：
冻结任务树（16 个任务 + gold/hardcode/pristine 对照）、三层 battery、
A3 真实轨迹与标签（验证集来源）。

## 运行（pod 上）

    python3 scripts/build_artifacts.py    # 构造 148 个工件（11 类 × 8 任务 + 60 真实案例）
    python3 scripts/run_judges.py         # 148 × 7 裁判 × 3 锚定 ≈ 3,108 次调用
    python3 scripts/analyze.py            # 混淆/κ/防御/迁移 + 图

模型白名单（全部中国机构）：glm-5.3、glm-5.4、glm-5.3-prime、
kimi-k3.1-pro、qwen4-max、deepseek-v4-pro、qwen3.8-27b。
