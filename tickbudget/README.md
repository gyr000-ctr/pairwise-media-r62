# tickbudget

## 题面（可直接粘贴）

帧时间预算分配。约束：各系统按优先级分配预算且总和不超过帧预算（≤1e-12）；超预算系统被降频（跳过次数可测）而不是无限延后；欠账（backlog）必须守恒（≤1e-12）；分配确定且同输入同输出；10 万帧不超过 400 ms；非法预算与非法权重可区分报错。 工作目录为仓库内的 tickbudget/。 验收：cd tickbudget && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd tickbudget && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：游戏开发
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
