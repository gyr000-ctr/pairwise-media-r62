"""buffpriority 核心 API（仅标准库）。

Buff 优先级与互斥组：

* 同一互斥组（``group``）内只保留优先级最高的 buff。优先级相等时保留最新
  施加的那一个（本次施加替换旧者）。优先级低于当前最高者的施加会被确定性
  淘汰，不改变任何状态，也不会在最高者被移除后“复活”。
* 不同互斥组之间叠加：总乘子是各生效 buff 乘子的乘积。乘法可交换，任意
  施加顺序下结果的差异不超过 ``1e-12``。
* 乘子以增量维护；移除时对规模较小的生效集合按施加顺序整体重算，移除后
  取值精确恢复（误差不超过 ``1e-12``）。
* 非法组、非法优先级、非法乘子使用互不相同的异常类型（均继承自
  :class:`ValueError`），可区分报错。
"""

from __future__ import annotations

import math
import numbers
from typing import Dict, List, NamedTuple

__all__ = [
    "BuffPriority",
    "Buff",
    "BuffPriorityError",
    "InvalidGroupError",
    "InvalidPriorityError",
    "InvalidMultiplierError",
    "InvalidNameError",
    "UnknownBuffError",
]


# ---------------------------------------------------------------------------
# 异常（全部继承 ValueError；额外细分便于区分）
# ---------------------------------------------------------------------------


class BuffPriorityError(ValueError):
    """buffpriority 参数错误的基类。"""


class InvalidGroupError(BuffPriorityError):
    """非法互斥组。"""


class InvalidPriorityError(BuffPriorityError):
    """非法优先级。"""


class InvalidMultiplierError(BuffPriorityError):
    """非法乘子。"""


class InvalidNameError(BuffPriorityError):
    """非法 buff 名称。"""


class UnknownBuffError(BuffPriorityError, KeyError):
    """移除不存在的 buff（同时可按 ValueError / KeyError 捕获）。"""


# ---------------------------------------------------------------------------
# 公开数据结构
# ---------------------------------------------------------------------------


class Buff(NamedTuple):
    """处于生效状态的 buff（``active()`` 的元素）。"""

    name: str
    group: str
    priority: int
    mult: float


class _Entry(NamedTuple):
    """内部条目，额外记录施加序号（用于稳定排序与精确重算）。"""

    name: str
    group: str
    priority: int
    mult: float
    seq: int


# ---------------------------------------------------------------------------
# 参数校验
# ---------------------------------------------------------------------------


def _check_name(name) -> str:
    if not isinstance(name, str) or not name:
        raise InvalidNameError("buff 名称必须是非空字符串：%r" % (name,))
    return name


def _check_group(group) -> str:
    if not isinstance(group, str) or not group.strip():
        raise InvalidGroupError("互斥组必须是非空字符串：%r" % (group,))
    return group


def _check_priority(priority) -> int:
    # bool 是 int 的子类，但不应被当成合法优先级。
    if isinstance(priority, bool) or not isinstance(priority, numbers.Real):
        raise InvalidPriorityError("优先级必须是整数：%r" % (priority,))
    value = float(priority)
    if not math.isfinite(value):
        raise InvalidPriorityError("优先级必须是有限整数：%r" % (priority,))
    if value != int(value):
        raise InvalidPriorityError("优先级必须是整数：%r" % (priority,))
    if value < 0:
        raise InvalidPriorityError("优先级不能为负数：%r" % (priority,))
    return int(value)


def _check_mult(mult) -> float:
    if isinstance(mult, bool) or not isinstance(mult, numbers.Real):
        raise InvalidMultiplierError("乘子必须是实数：%r" % (mult,))
    value = float(mult)
    if not math.isfinite(value):
        raise InvalidMultiplierError("乘子必须是有限数：%r" % (mult,))
    if value < 0.0:
        raise InvalidMultiplierError("乘子不能为负数：%r" % (mult,))
    return value


# 生效集合不超过该规模时，移除后整体重算乘子积，结果与直接按施加顺序
# 连乘位级一致；更大规模改用除法，保证 10 万次操作仍在 300 ms 以内。
_RECOMPUTE_LIMIT = 64


# ---------------------------------------------------------------------------
# 主体
# ---------------------------------------------------------------------------


class BuffPriority:
    """互斥组 + 优先级 + 跨组乘子叠加。"""

    def __init__(self):
        # group -> 该组当前胜出的条目
        self._groups: Dict[str, _Entry] = {}
        # name -> 条目；名称全局唯一，且插入顺序与施加序号一致
        # （重名时先删除再插入，得到新的最大序号）。
        self._by_name: Dict[str, _Entry] = {}
        self._next_seq = 0
        # 乘子积；零乘子单独计数以避免除零。
        self._prod = 1.0
        self._zeros = 0

    # -- 内部工具 ---------------------------------------------------------

    def _recompute(self) -> None:
        """按施加顺序（即字典插入顺序）重算乘子积。"""
        prod = 1.0
        zeros = 0
        for entry in self._by_name.values():
            if entry.mult == 0.0:
                zeros += 1
            else:
                prod *= entry.mult
        self._prod = prod
        self._zeros = zeros

    def _remove_entry(self, name: str) -> None:
        entry = self._by_name.pop(name)
        if self._groups.get(entry.group) is entry:
            del self._groups[entry.group]

        if entry.mult == 0.0:
            self._zeros -= 1
            self._recompute()
            return

        if (
            self._prod == 0.0
            or not math.isfinite(self._prod)
            or len(self._by_name) <= _RECOMPUTE_LIMIT
        ):
            self._recompute()
            return

        new_prod = self._prod / entry.mult
        if not math.isfinite(new_prod) or new_prod == 0.0:
            self._recompute()
            return
        self._prod = new_prod

    # -- 公开 API ---------------------------------------------------------

    def apply(self, name, group, priority, mult) -> float:
        """施加一个 buff，返回施加后的总乘子（``float``）。

        同组只保留优先级最高者；优先级相等时保留最新。若本次优先级低于
        该组当前最高者，则本次施加被淘汰且不改变状态（即使名称相同，旧
        定义也保持不变）。
        """
        name = _check_name(name)
        group = _check_group(group)
        priority = _check_priority(priority)
        mult = _check_mult(mult)

        current = self._groups.get(group)
        if current is not None and priority < current.priority:
            return self.value()

        # 本次施加胜出：替换该组当前胜出者。
        if current is not None:
            self._remove_entry(current.name)
        # 同名 buff 换了组（或与胜出者同名已被移除）时清理旧定义。
        if name in self._by_name:
            self._remove_entry(name)

        entry = _Entry(name, group, priority, mult, self._next_seq)
        self._next_seq += 1
        self._by_name[name] = entry
        self._groups[group] = entry

        if entry.mult == 0.0:
            self._zeros += 1
        else:
            self._prod *= entry.mult
            if not math.isfinite(self._prod):
                self._recompute()
        return self.value()

    def remove(self, name) -> float:
        """按名称移除一个生效 buff，返回移除后的总乘子（``float``）。

        名称不存在时抛出 :class:`UnknownBuffError`（可按 ``KeyError`` 或
        ``ValueError`` 捕获）。被淘汰的 buff 从未驻留，因此移除胜出者不会
        使更低的优先级“复活”。
        """
        if not isinstance(name, str) or not name:
            raise InvalidNameError("buff 名称必须是非空字符串：%r" % (name,))
        if name not in self._by_name:
            raise UnknownBuffError(name)
        self._remove_entry(name)
        return self.value()

    def active(self) -> List[Buff]:
        """当前生效的 buff 列表。

        排序稳定：优先级高者在前；优先级相等时先施加者在前。
        """
        entries = sorted(
            self._by_name.values(), key=lambda e: (-e.priority, e.seq)
        )
        return [Buff(e.name, e.group, e.priority, e.mult) for e in entries]

    def value(self) -> float:
        """当前总乘子（各互斥组胜出者乘子之积）。"""
        if self._zeros:
            return 0.0
        return float(self._prod)
