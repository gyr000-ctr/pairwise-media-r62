# sightcone

## 题面（可直接粘贴）

视野锥与遮挡判定。约束：视锥由半角与外半径定义，判定与解析式一致（≤1e-12）；必须用射线步进检测遮挡且步长影响可测（步长减半结果收敛）；边界（恰在锥边/恰在半径上）判定规则确定；1 万次判定不超过 400 ms；非法半角可区分报错。 工作目录为仓库内的 sightcone/。 验收：cd sightcone && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd sightcone && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：游戏开发
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
