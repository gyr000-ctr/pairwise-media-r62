# inventorysort

## 题面（可直接粘贴）

背包排序与装箱合并。约束：排序键多级且稳定，必须逐对校验全序性质（反对称与传递性）；堆叠合并用贪心装箱，堆数不超过理论下限 +1（下限 = ceil(总量/上限)）；合并后总量守恒（≤1e-12）；排序后同键保持原序；1 万物品不超过 400 ms；非法键与非法上限可区分报错。 工作目录为仓库内的 inventorysort/。 验收：cd inventorysort && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd inventorysort && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：游戏开发
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
