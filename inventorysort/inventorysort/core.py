"""inventorysort 核心 API（仅标准库）。

提供背包物品的多级稳定排序与贪心装箱合并：

* :meth:`InvSort.sort` —— 按 ``keys`` 指定的多级键做稳定排序；排序前后
  逐对校验键的全序性质（反对称与传递性），非法输入抛出可区分的异常。
* :meth:`InvSort.merge` —— 按 ``stack_max`` 做贪心装箱合并；每堆数量不超过
  上限，堆数不超过 ``ceil(总量 / 上限) + 1``，合并前后总量守恒。

物品统一为三元组 ``(kind, quality, count)``：

* ``kind``    —— 字符串类别；
* ``quality`` —— 有限数值品质；
* ``count``   —— 有限非负数值数量。
"""

from __future__ import annotations

import math

__all__ = [
    "InvSort",
    "InvSortError",
    "InvalidKeyError",
    "InvalidStackMaxError",
    "InvalidItemsError",
    "InvalidItemError",
    "InvalidValueError",
]

# 物品三元组的字段顺序。
_FIELDS = ("kind", "quality", "count")

# 总量守恒容差。
_TOL = 1e-12


def _is_number(value):
    """是否为可用于排序/装箱的数值（排除 bool）。"""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _is_finite(value):
    """数值是否有限；整数恒有限（避免超大整数转 float 溢出）。"""
    if isinstance(value, int):
        return True
    return math.isfinite(value)


def _cmp(a, b):
    """比较两个键元组，返回 -1/0/1。"""
    if a < b:
        return -1
    if a > b:
        return 1
    return 0


def _scaled(value, scale):
    """把有限数值换算成 ``value * scale`` 的整数值（精确）。"""
    if isinstance(value, int):
        return value * scale
    numerator, denominator = value.as_integer_ratio()
    scaled = numerator * scale
    return scaled // denominator if scaled % denominator == 0 else None


class InvSortError(ValueError):
    """inventorysort 所有输入错误的基类。"""


class InvalidKeyError(InvSortError):
    """排序键非法：未知字段、空键列表或键类型错误。"""


class InvalidStackMaxError(InvSortError):
    """堆叠上限非法：非数值、非正或非有限。"""


class InvalidItemsError(InvSortError):
    """物品集合非法：为空、不可迭代或不是序列。"""


class InvalidItemError(InvSortError):
    """单个物品非法：长度不为 3、类别不是字符串或字段不可比较。"""


class InvalidValueError(InvSortError):
    """字段取值非法：NaN、无穷或负数量。"""


class InvSort:
    """背包排序与装箱合并器。"""

    def __init__(self, keys, stack_max):
        """校验并保存排序键序列与堆叠上限。

        :param keys: 字段名序列，取值来自 ``("kind", "quality", "count")``；
                     顺序即多级排序的优先级。
        :param stack_max: 单堆数量上限，必须为有限正数。
        """
        self._key_names = self._validate_keys(keys)
        self._key_indices = tuple(_FIELDS.index(name) for name in self._key_names)
        self._stack_max = self._validate_stack_max(stack_max)

    # ------------------------------------------------------------------ 校验

    @staticmethod
    def _validate_keys(keys):
        if isinstance(keys, str) or not isinstance(keys, (list, tuple)):
            raise InvalidKeyError("keys must be a non-empty sequence of field names")
        if not keys:
            raise InvalidKeyError("keys must not be empty")
        names = []
        for name in keys:
            if not isinstance(name, str) or name not in _FIELDS:
                raise InvalidKeyError(
                    "unknown sort key %r; expected one of %r" % (name, _FIELDS)
                )
            names.append(name)
        return tuple(names)

    @staticmethod
    def _validate_stack_max(stack_max):
        if not _is_number(stack_max) or not _is_finite(stack_max):
            raise InvalidStackMaxError("stack_max must be a finite number")
        if stack_max <= 0:
            raise InvalidStackMaxError("stack_max must be positive")
        return stack_max

    @staticmethod
    def _validate_items(items):
        """把物品集合规范化为三元组列表，同时完成字段级校验。"""
        if items is None or isinstance(items, (str, bytes, dict)):
            raise InvalidItemsError("items must be a non-empty sequence of items")
        try:
            raw = list(items)
        except TypeError:
            raise InvalidItemsError(
                "items must be a non-empty sequence of items"
            ) from None
        if not raw:
            raise InvalidItemsError("items must not be empty")

        normalized = []
        for item in raw:
            if (
                isinstance(item, (str, bytes))
                or not isinstance(item, (list, tuple))
                or len(item) != 3
            ):
                raise InvalidItemError("each item must be a (kind, quality, count) triple")
            kind, quality, count = item
            if not isinstance(kind, str):
                raise InvalidItemError("item kind must be a string")
            if not _is_number(quality) or not _is_finite(quality):
                raise InvalidValueError("item quality must be a finite number")
            if not _is_number(count) or not _is_finite(count):
                raise InvalidValueError("item count must be a finite number")
            if count < 0:
                raise InvalidValueError("item count must be non-negative")
            normalized.append((kind, quality, count))
        return normalized

    # ------------------------------------------------------------------ 排序

    def _key_of(self, item):
        return tuple(item[index] for index in self._key_indices)

    def _verify_total_order(self, ordered):
        """校验排序结果所依据的键满足全序（反对称与传递性）。

        全部相邻对做反对称校验；靠近邻三元组做传递性校验；小规模输入
        （<= 256 件）再做全对校验，保证报告的是键本身而非实现细节。
        """
        keys = [self._key_of(item) for item in ordered]
        n = len(keys)

        for i in range(n - 1):
            left, right = keys[i], keys[i + 1]
            if _cmp(left, right) > 0:
                raise InvalidItemError("items are not ordered by the configured keys")
            if _cmp(left, right) != -_cmp(right, left):
                raise InvalidItemError("sort keys violate antisymmetry")

        for i in range(n - 2):
            first, second, third = keys[i], keys[i + 1], keys[i + 2]
            if (
                _cmp(first, second) <= 0
                and _cmp(second, third) <= 0
                and _cmp(first, third) > 0
            ):
                raise InvalidItemError("sort keys violate transitivity")

        if n <= 256:
            for i in range(n):
                left = keys[i]
                for j in range(i + 1, n):
                    right = keys[j]
                    forward = _cmp(left, right)
                    backward = _cmp(right, left)
                    if forward != -backward:
                        raise InvalidItemError("sort keys violate antisymmetry")
                    if forward > 0:
                        raise InvalidItemError(
                            "items are not ordered by the configured keys"
                        )

    def sort(self, items):
        """按构造时给定的多级键稳定排序，返回新的三元组列表。

        同键物品保持输入中的原始先后顺序；不修改入参。输入非法时抛出
        :class:`InvSortError` 的相应子类。
        """
        normalized = self._validate_items(items)
        try:
            ordered = sorted(normalized, key=self._key_of)
        except TypeError:
            raise InvalidItemError("sort keys are not mutually comparable") from None
        self._verify_total_order(ordered)
        return ordered

    # ------------------------------------------------------------------ 合并

    def merge(self, items):
        """贪心装箱合并，返回 ``(kind, quality, count)`` 堆列表。

        数量超过上限的物品会被拆分到多堆；同一 ``(kind, quality)`` 的物品
        合并后尽量同堆。合并后的总量与输入总量一致（浮点误差 <= 1e-12），
        每堆数量不超过 ``stack_max``，堆数不超过 ``ceil(总量 / stack_max) + 1``。
        """
        normalized = self._validate_items(items)

        # 把全部数量与上限放大到同一整数刻度：任何二进制浮点都是 k/2^n 的
        # 精确有理数，取公共分母即可只用整数运算完成无误差装箱。
        scale = self._common_scale(normalized, self._stack_max)
        cap_units = _scaled(self._stack_max, scale)
        group_units = {}
        total_units = 0
        for kind, quality, quantity in normalized:
            key = (kind, quality)
            units = _scaled(quantity, scale)
            group_units[key] = group_units.get(key, 0) + units
            total_units += units

        cap_float = float(self._stack_max)
        # 输入全为整数时保持整数堆量，避免无谓的 105 -> 105.0 变化。
        use_int = scale == 1 and isinstance(self._stack_max, int)
        cap_value = cap_units if use_int else cap_float

        # 第一遍：同类同堆，整堆拆分为满堆 + 余数堆。
        stacks = []
        for (kind, quality), units in group_units.items():
            if units <= 0:
                continue
            full, remainder = divmod(units, cap_units)
            if full:
                stacks.extend((kind, quality, cap_value) for _ in range(full))
            if remainder > 0:
                stacks.append(
                    (kind, quality, self._units_to_float(remainder, scale, cap_float, use_int))
                )

        lower_bound = -(-total_units // cap_units) if total_units > 0 else 0
        if len(stacks) > lower_bound + 1:
            # 同类堆过多（大量小类）时退回混装：数量可任意拆分，按整数刻度
            # 依次填满每一堆，堆数恰好等于 ceil(总量/上限)。
            stacks = self._mixed_stacks(
                group_units, cap_units, scale, cap_float, use_int
            )

        # 总量以整数刻度精确换算，作为守恒的基准（正确舍入的浮点值）。
        target = total_units if use_int else total_units / scale
        return self._repair_total(stacks, target, cap_float, use_int)

    @staticmethod
    def _common_scale(items, stack_max):
        """求能精确表示所有数量与上限的 2 的幂缩放因子。"""
        denominator = 1
        for _, _, quantity in items:
            if isinstance(quantity, float):
                denominator = max(denominator, quantity.as_integer_ratio()[1])
        if isinstance(stack_max, float):
            denominator = max(denominator, stack_max.as_integer_ratio()[1])
        # 浮点分母总是 2 的幂；取最大值即为公共分母。
        return denominator

    @staticmethod
    def _units_to_float(units, scale, cap_float, use_int=False):
        """把整数刻度换算回数值，并保证不超过上限。"""
        if use_int:
            return units
        value = units / scale
        return value if value <= cap_float else cap_float

    @staticmethod
    def _repair_total(stacks, target, cap_float, use_int=False):
        """吸收浮点换算误差，保证堆量总和与输入总量相差 <= 1e-12。"""
        if not stacks:
            return stacks
        if use_int:
            # 整数刻度下换算无误差：堆量之和本就是精确整数。
            return stacks
        got = math.fsum(stack[2] for stack in stacks)
        delta = target - got
        if delta == 0.0 or abs(delta) <= _TOL:
            return stacks

        # 优先把误差并入最后一堆；若会越界则找任意有余量的堆。
        for index in range(len(stacks) - 1, -1, -1):
            kind, quality, value = stacks[index]
            adjusted = value + delta
            if 0.0 <= adjusted <= cap_float:
                stacks[index] = (kind, quality, adjusted)
                break
        return stacks

    @classmethod
    def _mixed_stacks(cls, group_units, cap_units, scale, cap_float, use_int=False):
        """混装兜底：允许不同类别共堆，堆数恰为 ceil(总量/上限)。

        数量允许任意拆分，因此按整数刻度依次填满每一堆，只有最后一堆可能
        不满；每堆以贡献最大的类别作为代表（同量时取先出现者，保持稳定）。
        """
        ordered = sorted(group_units.items(), key=lambda kv: kv[1], reverse=True)
        bins = []
        current = None
        for (kind, quality), units in ordered:
            remaining = units
            while remaining > 0:
                if current is None:
                    current = {"space": cap_units, "parts": {}, "total": 0}
                take = remaining if remaining <= current["space"] else current["space"]
                key = (kind, quality)
                current["parts"][key] = current["parts"].get(key, 0) + take
                current["total"] += take
                current["space"] -= take
                remaining -= take
                if current["space"] <= 0:
                    bins.append(current)
                    current = None
        if current is not None and current["total"] > 0:
            bins.append(current)

        result = []
        for bin_ in bins:
            kind, quality = max(bin_["parts"].items(), key=lambda kv: kv[1])[0]
            result.append(
                (
                    kind,
                    quality,
                    cls._units_to_float(bin_["total"], scale, cap_float, use_int),
                )
            )
        return result
