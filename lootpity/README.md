# lootpity

## 题面（可直接粘贴）

保底计数与概率提升。约束：第 N 次必出且不提前（逐次模拟校验）；概率随计数线性/分段提升且与解析式 ≤1e-9；命中后计数清零；不同稀有度独立计数；同种子可复现；10 万次抽取不超过 400 ms；非法保底次数可区分报错。 工作目录为仓库内的 lootpity/。 验收：cd lootpity && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd lootpity && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：游戏开发
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
