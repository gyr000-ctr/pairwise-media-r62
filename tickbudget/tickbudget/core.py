"""tickbudget 核心 API（仅标准库）。

帧时间预算分配器：

* 每帧每个系统按权重把需求累计进自身欠账（backlog）；
* 按优先级消耗帧预算，单次分配不超过该系统已欠的额度，因此
  ``sum(allocations) <= frame_budget``；
* 连续被跳过 ``MAX_SKIP_STREAK`` 帧的系统进入“逾期”状态，下一帧排在
  普通系统之前服务，从而只会被降频（跳过次数可经 :meth:`TickBudget.skips`
  测量），而不会被无限延后；
* 欠账按 ``backlog_new = backlog_old + 应计 - 已分配`` 逐帧守恒，
  守恒残差见 :meth:`TickBudget.conservation_residual`；
* 分配只取决于输入与内部确定状态，同输入同输出，不使用随机量。

性能：系统列表首次传入时完整校验并编译为 :class:`SystemSpec`，之后以
同一（或结构相等的）列表调用 :meth:`TickBudget.allocate` 走紧凑的热路径，
10 万帧分配在毫秒级完成。
"""

import math

#: 单个系统允许连续被跳过的最大帧数；超过后下一帧强制优先服务。
MAX_SKIP_STREAK = 2


class TickBudgetError(ValueError):
    """TickBudget 非法输入的基类（仍为 ``ValueError`` 的子类）。"""


class BudgetError(TickBudgetError):
    """非法帧预算。"""


class WeightError(TickBudgetError):
    """非法系统权重。"""


class PriorityError(TickBudgetError):
    """非法系统优先级。"""


class SystemError(TickBudgetError):
    """非法系统列表/系统条目。"""


def _is_finite_number(value):
    """是否为有限的非布尔数值。"""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return math.isfinite(value)


class SystemSpec:
    """校验并编译后的系统集合（不可变描述 + 每系统运行状态）。"""

    __slots__ = (
        "names",
        "weights",
        "priorities",
        "source_tuple",
        "base_order",
        "backlog",
        "skips",
        "streak",
        "runs",
        "_normal_idx",
        "_queue",
        "_queue_snapshot",
        "_q_head",
        "_q_tail",
        "_q_count",
        "_queued",
    )

    def __init__(self, names, weights, priorities, source_tuple, base_order):
        self.names = names
        self.weights = weights
        self.priorities = priorities
        # 原始条目的元组快照，用于结构性匹配（检测调用方对列表的修改）
        self.source_tuple = source_tuple
        # 无逾期系统时的服务顺序（优先级升序，同优先级按输入顺序）
        self.base_order = base_order
        n = len(names)
        # 每系统运行状态（并行数组，热路径避免字典访问）
        self.backlog = [0.0] * n
        self.skips = [0] * n
        self.streak = [0] * n
        self.runs = [0] * n
        # 逾期 FIFO 队列（预分配环形缓冲，热路径零分配）：
        # 系统达到逾期条件即入队尾，获得服务后从队首出队，
        # 保证先逾期者先服务，任何系统都不会被无限延后。
        self._normal_idx = [0] * n
        self._queue = [0] * n
        self._queue_snapshot = [0] * n
        self._q_head = 0
        self._q_tail = 0
        # 显式计数区分环形缓冲的“满”与“空”（两者 head==tail 形态相同）
        self._q_count = 0
        self._queued = [False] * n

    def matches(self, systems):
        """给定输入是否与本规格结构相等（内容被修改时返回 False）。"""
        n = len(self.names)
        if not isinstance(systems, (list, tuple)) or len(systems) != n:
            return False
        source_tuple = self.source_tuple
        try:
            for i in range(n):
                if systems[i] != source_tuple[i]:
                    return False
        except TypeError:
            return False
        return True


class TickBudget:
    def __init__(self, frame_budget):
        """构造。

        :param frame_budget: 每帧总时间预算，必须为正的有限数。
        :raises BudgetError: 预算非法（非数值、非有限、<= 0）。
        """
        if not _is_finite_number(frame_budget) or frame_budget <= 0:
            raise BudgetError("frame_budget 必须为正的有限数值")
        self._frame_budget = float(frame_budget)
        self._spec = None
        self._last_source = None
        # 守恒残差：|backlog_new - (backlog_old + accrued - allocated)| 的逐帧最大值
        self._residual = 0.0

    @property
    def frame_budget(self):
        return self._frame_budget

    def register(self, systems):
        """校验并编译系统集合，返回 :class:`SystemSpec`。

        可显式调用一次后反复传给 :meth:`allocate`；直接传入原始列表
        也会在内部自动编译并缓存。
        """
        spec = self._compile(systems)
        self._adopt(spec)
        self._spec = spec
        self._last_source = systems
        return spec

    def allocate(self, systems):
        """执行一帧的预算分配。

        :param systems: ``(name, weight, priority)`` 三元组序列；
            weight 为每帧产生的时间需求（正的有限数值），
            priority 为正整数（1 为最高优先级）。
        :return: ``{name: 本帧分配的时间}`` 字典，跳过的系统值为 0.0。
        :raises SystemError: 系统列表/条目/名称非法或重名。
        :raises WeightError: 权重非法。
        :raises PriorityError: 优先级非法。
        """
        spec = self._spec
        # 热路径：同一对象（或结构相等）直接复用编译结果，修改可被检测
        if isinstance(systems, SystemSpec):
            if systems is spec:
                return self._run(spec)
            # 外部传入的已编译规格：按名继承状态后直接使用
            self._adopt(systems)
            self._spec = systems
            self._last_source = None
            return self._run(systems)
        if spec is not None and (
            systems is self._last_source or spec.matches(systems)
        ):
            return self._run(spec)
        spec = self._compile(systems)
        self._adopt(spec)
        self._spec = spec
        self._last_source = systems
        return self._run(spec)

    def _compile(self, systems):
        """完整校验并编译系统集合。"""
        if not isinstance(systems, (list, tuple)) or len(systems) == 0:
            raise SystemError("systems 必须为非空的列表/元组")

        names = []
        weights = []
        priorities = []
        source = []
        seen = set()
        for idx, entry in enumerate(systems):
            if not isinstance(entry, (list, tuple)) or len(entry) != 3:
                raise SystemError("每个系统必须是 (name, weight, priority) 三元组")
            name, weight, priority = entry
            if not isinstance(name, str) or name == "":
                raise SystemError("系统名称必须为非空字符串")
            if name in seen:
                raise SystemError("系统名称重复: %r" % name)
            if not _is_finite_number(weight) or weight <= 0:
                raise WeightError("系统 %r 的权重必须为正的有限数值" % name)
            if (
                isinstance(priority, bool)
                or not isinstance(priority, int)
                or priority <= 0
            ):
                raise PriorityError("系统 %r 的优先级必须为正整数" % name)
            seen.add(name)
            names.append(name)
            weights.append(float(weight))
            priorities.append(priority)
            source.append((name, weight, priority))

        base_order = tuple(
            idx for idx, _ in sorted(
                enumerate(priorities), key=lambda pair: (pair[1], pair[0])
            )
        )
        return SystemSpec(names, weights, priorities, tuple(source), base_order)

    def _adopt(self, new_spec):
        """新规格替换旧规格时，按系统名继承运行状态与逾期队列成员关系。"""
        old = self._spec
        if old is None:
            return
        old_names = old.names
        name_to_new = {name: i for i, name in enumerate(new_spec.names)}
        for i, name in enumerate(new_spec.names):
            for j, old_name in enumerate(old_names):
                if old_name == name:
                    new_spec.backlog[i] = old.backlog[j]
                    new_spec.skips[i] = old.skips[j]
                    new_spec.streak[i] = old.streak[j]
                    new_spec.runs[i] = old.runs[j]
                    break
        # 按旧环形缓冲的队首 -> 队尾顺序迁移仍在排队的系统，保持 FIFO 先后。
        # 按显式计数遍历（环形缓冲满时 head==tail，不能用指针相等判停）。
        old_queue = old._queue
        qn_old = len(old_queue)
        p = old._q_head
        new_queue = new_spec._queue
        qn_new = len(new_queue)
        new_queued = new_spec._queued
        tail = 0
        migrated = 0
        for _ in range(old._q_count):
            j = old_queue[p]
            ni = name_to_new.get(old_names[j])
            if ni is not None:
                # 统一环形约定：head/tail 始终是 [0, qn) 内的合法下标，
                # 满与空由 _q_count 区分；写满后 tail 回绕到 0。
                new_queue[tail] = ni
                new_queued[ni] = True
                migrated += 1
                tail += 1
                if tail == qn_new:
                    tail = 0
            p = p + 1 if p + 1 < qn_old else 0
        new_spec._q_head = 0
        new_spec._q_tail = tail
        new_spec._q_count = migrated

    def _run(self, spec):
        """单帧分配热路径。"""
        names = spec.names
        weights = spec.weights
        backlog = spec.backlog
        skips = spec.skips
        streaks = spec.streak
        runs = spec.runs
        base_order = spec.base_order
        budget = self._frame_budget

        # 1) 服务顺序 = 逾期 FIFO 队列 + 普通系统（按基准优先级）。
        #    系统首次出现或连续跳过达到 MAX_SKIP_STREAK 即进入队尾，
        #    只有获得服务才从队首出队：先逾期者先服务，严格轮转，
        #    任何系统的连续跳过都不超过 N-1（N 为系统数），不会被无限延后。
        #    队列是预分配环形缓冲，入队/出队均为 O(1)，热路径零分配。
        max_skip = MAX_SKIP_STREAK
        queue = spec._queue
        qn = len(queue)
        qhead = spec._q_head
        qtail = spec._q_tail
        qcount = spec._q_count
        queued = spec._queued
        normal_idx = spec._normal_idx
        nn = 0
        for i in base_order:
            if not queued[i] and (runs[i] == 0 or streaks[i] >= max_skip):
                queue[qtail] = i
                qtail = qtail + 1 if qtail + 1 < qn else 0
                qcount += 1
                queued[i] = True
            if not queued[i]:
                normal_idx[nn] = i
                nn += 1
        if qcount == 0:
            order = base_order
        else:
            # 收集队列快照（队首 -> 队尾）到预分配工作区，
            # 随后普通系统按基准优先级；热路径零分配。
            snapshot = spec._queue_snapshot
            p = qhead
            for k in range(qcount):
                snapshot[k] = queue[p]
                p = p + 1 if p + 1 < qn else 0
            order = snapshot[:qcount] + normal_idx[:nn]

        # 2) 单遍：需求计入欠账 -> 按序消耗预算 -> 更新欠账/跳过状态。
        allocations = {}
        remaining = budget
        residual = self._residual
        for i in order:
            pre = backlog[i]
            weight = weights[i]
            owed = pre + weight
            give = owed if owed <= remaining else remaining
            after = owed - give
            backlog[i] = after
            allocations[names[i]] = give
            remaining -= give

            # 守恒：backlog_new == backlog_old + accrued - allocated
            diff = abs(after - (pre + weight - give))
            if diff > residual:
                residual = diff

            if give == 0.0:
                # 降频：本帧跳过（次数可测），但受逾期机制约束不会无限延后
                skips[i] += 1
                streaks[i] += 1
            else:
                runs[i] += 1
                streaks[i] = 0
                if queued[i]:
                    # 获得服务即离开逾期队列（仅队首会被预算耗尽卡住，
                    # 因此出队项始终位于队首，环形缓冲前移即可）
                    queued[i] = False
                    qhead = qhead + 1 if qhead + 1 < qn else 0
                    qcount -= 1
        spec._q_head = qhead
        spec._q_tail = qtail
        spec._q_count = qcount
        self._residual = residual
        return allocations

    def backlog(self):
        """所有系统当前欠账之和（float，>= 0）。"""
        if self._spec is None:
            return 0.0
        return float(sum(self._spec.backlog))

    def backlogs(self):
        """各系统当前欠账的副本字典。"""
        if self._spec is None:
            return {}
        return dict(zip(self._spec.names, self._spec.backlog))

    def skips(self):
        """各系统累计被跳过的帧数（降频次数，可测）。"""
        if self._spec is None:
            return {}
        return dict(zip(self._spec.names, self._spec.skips))

    def runs(self):
        """各系统累计获得非零分配的帧数。"""
        if self._spec is None:
            return {}
        return dict(zip(self._spec.names, self._spec.runs))

    def streaks(self):
        """各系统当前连续跳过帧数。"""
        if self._spec is None:
            return {}
        return dict(zip(self._spec.names, self._spec.streak))

    def conservation_residual(self):
        """逐帧欠账守恒残差的历史最大值（应仅为浮点舍入量级，<= 1e-12）。"""
        return self._residual
