"""lootpity 核心 API：保底计数与概率提升（仅标准库）。

模型
----
- 计数 ``c`` 从 0 开始，表示"距离上次命中以来已经抽了多少次"。
- 概率（解析式）::

      p(c) = min(1.0, base + step * c)        (c < pity_n)

  ``>= pity_n`` 的计数视为必定命中（返回 1.0）。
- 第 ``pity_n`` 次抽取必定命中且绝不提前：第 ``pity_n`` 次对应计数
  ``pity_n - 1``，此时 ``pull`` 强制命中，与随机数无关。
- 命中后计数清零；未命中则计数加一。
- 每个 :class:`LootPity` 实例独立维护自己的计数，不同稀有度互不影响。
- ``pull`` 是 (种子, 计数) 的纯函数，同一实例上同样的种子序列可完全复现。

"""  # noqa: D205

import math
import operator

__all__ = [
    "LootPity",
    "LootPityError",
    "InvalidBase",
    "InvalidPity",
    "InvalidStep",
]

_MASK64 = (1 << 64) - 1

# splitmix64 常量
_ADD = 0x9E3779B97F4A7C15
_MUL1 = 0xBF58476D1CE4E5B9
_MUL2 = 0x94D049BB133111EB
_TWO64 = float(1 << 64)


class LootPityError(ValueError):
    """所有非法配置的统一基类（仍是 ``ValueError``）。"""


class InvalidBase(LootPityError):
    """``base`` 非法。"""


class InvalidPity(LootPityError):
    """``pity_n`` 非法。"""


class InvalidStep(LootPityError):
    """``step`` 非法。"""


def _mix64(x):
    """splitmix64 混合函数，返回 64 位无符号整数。"""
    x = (x + _ADD) & _MASK64
    x = ((x ^ (x >> 30)) * _MUL1) & _MASK64
    x = ((x ^ (x >> 27)) * _MUL2) & _MASK64
    return x ^ (x >> 31)


def _check_real(value, name, exc):
    """校验有限实数（拒绝 bool / NaN / inf）。"""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise exc(f"invalid {name}: 必须是实数，收到 {value!r}")
    value = float(value)
    if not math.isfinite(value):
        raise exc(f"invalid {name}: 必须是有限实数，收到 {value!r}")
    return value


def _as_index(value):
    """严格转为非负整数计数。"""
    if isinstance(value, bool):
        raise ValueError(f"invalid counter: 必须是非负整数，收到 {value!r}")
    try:
        result = operator.index(value)
    except TypeError:
        raise TypeError(f"invalid counter: 必须是非负整数，收到 {value!r}")
    if result < 0:
        raise ValueError(f"invalid counter: 必须是非负整数，收到 {value!r}")
    return result


class LootPity:
    """单个稀有度通道的保底计数器。"""

    def __init__(self, base, pity_n, step):
        """构造。

        :param base: 基础概率，须满足 ``0 < base < 1``。
        :param pity_n: 保底次数 N（>= 1，整数），第 N 次必定命中。
        :param step: 每次未命中后概率的线性增量，须 ``> 0``。
        """
        if isinstance(pity_n, bool) or not isinstance(pity_n, int):
            raise InvalidPity(
                f"invalid pity_n: 必须是整数，收到 {pity_n!r}"
            )
        if pity_n < 1:
            raise InvalidPity(
                f"invalid pity_n: 必须 >= 1，收到 {pity_n!r}"
            )

        base = _check_real(base, "base", InvalidBase)
        if not 0.0 < base < 1.0:
            raise InvalidBase(
                f"invalid base: 必须在 (0, 1) 内，收到 {base!r}"
            )

        step = _check_real(step, "step", InvalidStep)
        if step <= 0.0:
            raise InvalidStep(
                f"invalid step: 必须 > 0，收到 {step!r}"
            )

        # 保证解析式在到达保底前不会因溢出变成 inf；溢出由 min(1.0, ...) 兜底。
        self._base = base
        self._pity_n = pity_n
        self._step = step
        self._counter = 0

    # ------------------------------------------------------------------ 查询
    def probability(self, counter):
        """返回计数 ``counter`` 时下一次抽取的命中概率（解析式）。"""
        c = _as_index(counter)
        if c >= self._pity_n:
            return 1.0
        return min(1.0, self._base + self._step * c)

    def counter(self):
        """返回当前计数（距上次命中已抽取次数）。"""
        return self._counter

    # ------------------------------------------------------------------ 抽取
    def _unit(self, seed_state, counter):
        """把 (种子, 计数) 确定性地映射到 [0, 1) 的伪随机数。"""
        if isinstance(seed_state, bool):
            seed_state = int(seed_state)
        try:
            seed = operator.index(seed_state) & _MASK64
        except TypeError:
            raise TypeError(
                f"invalid seed_state: 必须是整数，收到 {seed_state!r}"
            )
        key = (seed + counter * _ADD) & _MASK64
        return _mix64(key) / _TWO64

    def pull(self, seed_state):
        """按种子抽一次，返回是否命中（``bool``）。

        第 ``pity_n`` 次（计数为 ``pity_n - 1``）强制命中，其余情况由
        ``_unit`` 与当前概率比较决定。命中后计数清零，否则加一。
        """
        n = self._pity_n
        c = self._counter
        if c >= n:  # 防御性：正常流程不会出现
            c = 0
            self._counter = 0

        if c == n - 1:
            hit = True
        else:
            # 计数必在 [0, n-2] 内，此处概率即解析式
            p = min(1.0, self._base + self._step * c)
            hit = self._unit(seed_state, c) < p

        if hit:
            self._counter = 0
        else:
            self._counter += 1
        return hit
