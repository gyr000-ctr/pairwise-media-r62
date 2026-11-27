# buffpriority

## 题面（可直接粘贴）

Buff 优先级与互斥组。约束：同互斥组只能保留优先级最高者（相等时保留最新），淘汰规则确定；跨组叠加且乘子可交换（≤1e-12）；优先级可配且排序稳定；移除后重新取值精确恢复（≤1e-12）；10 万次操作不超过 300 ms；非法组与非法优先级可区分报错。 工作目录为仓库内的 buffpriority/。 验收：cd buffpriority && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd buffpriority && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：游戏开发
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
