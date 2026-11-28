"""sightcone 核心 API（仅标准库）。

视野锥由半角 ``half_angle``（弧度）与外半径 ``radius`` 定义，
遮挡判定采用射线步进（ray marching），步长 ``step`` 直接决定采样密度。

判定约定
--------
* 锥内：目标点与光源的距离 ``d <= radius``，且与朝向夹角 ``a <= half_angle``。
  两个比较均按解析式 ``cos(a) >= cos(half_angle)`` 精确判定；边界（恰在
  锥边上、恰在半径上）视为**可见**（闭集）。
* 距离为 0 的点（与光源重合）位于锥内；此时朝向无需单位化也能定角。
* 射线步进：从 ``src`` 沿 ``src -> p`` 方向以 ``step`` 前进，采样点落在
  ``grid`` 的非零格子上即判为遮挡。距离 ``0 < t < d`` 内的采样点才参与判定；
  因此总采样次数为 ``ceil(d / step)``，步长减半采样数翻倍、结果单调收敛。
* 目标点本身所在的格子不参与遮挡判定（能看到该格不等于被它挡住）。

异常
----
构造与判定参数非法时抛 :class:`SightConeError`（同时是 ``ValueError``
与 ``TypeError`` 的子类），并携带可区分的 ``code`` 属性：

* ``"half_angle.type"`` / ``"half_angle.finite"`` / ``"half_angle.range"``
* ``"radius.type"`` / ``"radius.finite"`` / ``"radius.range"``
* ``"step.type"`` / ``"step.finite"`` / ``"step.range"``
* ``"grid.type"`` / ``"grid.empty"`` / ``"grid.ragged"``
* ``"src.type"`` / ``"src.finite"`` / ``"facing.type"`` / ``"facing.finite"`` /
  ``"facing.zero"`` / ``"point.type"`` / ``"point.finite"``

其中 ``*_angle.range`` 的 ``value`` 给出非法的半角，``code`` 互不相同，
因此非法半角可被单独识别与报错。
"""

import math

__all__ = ["SightCone", "SightConeError"]

_TWO_PI = 2.0 * math.pi


class SightConeError(ValueError, TypeError):
    """sightcone 的参数错误；``code`` 区分具体原因。"""

    def __init__(self, code, message, value=None):
        super().__init__(message)
        self.code = code
        self.value = value

    def __reduce__(self):  # 便于 pickle 往返
        return (type(self), (self.code, str(self), self.value))


def _is_number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _as_pair(value, what, code_prefix):
    """把标量/二元序列统一成 ``(x, y)`` 浮点对，并校验有限性。"""
    if _is_number(value):
        x = float(value)
        y = 0.0
    elif isinstance(value, (tuple, list)) and len(value) == 2:
        x, y = value
        if not (_is_number(x) and _is_number(y)):
            raise SightConeError(
                code_prefix + ".type", "%s 含非数值分量" % what, value
            )
        x = float(x)
        y = float(y)
    else:
        raise SightConeError(
            code_prefix + ".type", "%s 必须是 (x, y) 数值对" % what, value
        )
    if not (math.isfinite(x) and math.isfinite(y)):
        raise SightConeError(code_prefix + ".finite", "%s 含 NaN/Inf" % what, value)
    return x, y


class SightCone:
    """半角 ``half_angle``（弧度）、外半径 ``radius`` 的视野锥。

    ``step`` 是射线步进的采样步长（世界单位），越小越精确、越慢。
    """

    __slots__ = ("half_angle", "radius", "step", "_cos_half")

    def __init__(self, half_angle, radius, step):
        if not _is_number(half_angle):
            raise SightConeError(
                "half_angle.type", "half_angle 必须是实数（弧度）", half_angle
            )
        half_angle = float(half_angle)
        if not math.isfinite(half_angle):
            raise SightConeError(
                "half_angle.finite", "half_angle 必须是有限值", half_angle
            )
        if not (0.0 < half_angle < math.pi):
            raise SightConeError(
                "half_angle.range",
                "half_angle 必须满足 0 < half_angle < pi，收到 %r" % (half_angle,),
                half_angle,
            )

        if not _is_number(radius):
            raise SightConeError("radius.type", "radius 必须是实数", radius)
        radius = float(radius)
        if not math.isfinite(radius):
            raise SightConeError("radius.finite", "radius 必须是有限值", radius)
        if not radius > 0.0:
            raise SightConeError(
                "radius.range", "radius 必须为正数，收到 %r" % (radius,), radius
            )

        if not _is_number(step):
            raise SightConeError("step.type", "step 必须是实数", step)
        step = float(step)
        if not math.isfinite(step):
            raise SightConeError("step.finite", "step 必须是有限值", step)
        if not step > 0.0:
            raise SightConeError(
                "step.range", "step 必须为正数，收到 %r" % (step,), step
            )

        self.half_angle = half_angle
        self.radius = radius
        self.step = step
        # 用 cos 比较等价于解析式 angle <= half_angle；cos 在 [0, pi] 单调递减。
        self._cos_half = math.cos(half_angle)

    # ------------------------------------------------------------------ 判定

    def contains(self, src, facing, p):
        """``p`` 是否在锥内（闭集：恰在锥边 / 恰在半径上均为 True）。"""
        sx, sy = _as_pair(src, "src", "src")
        fx, fy = _as_pair(facing, "facing", "facing")
        px, py = _as_pair(p, "point", "point")

        flen = math.hypot(fx, fy)
        if flen == 0.0:
            raise SightConeError("facing.zero", "facing 不能是零向量", facing)

        dx = px - sx
        dy = py - sy
        dist = math.hypot(dx, dy)

        # 半径判定：闭区间，恰好等于半径视为可见。
        if dist > self.radius:
            return False

        # 与光源重合：方向角未定义但必在锥内。
        if dist == 0.0:
            return True

        # cos(夹角) >= cos(半角)，与解析式 angle <= half_angle 完全一致。
        cos_angle = (dx * fx + dy * fy) / (dist * flen)
        return cos_angle >= self._cos_half

    def visible(self, grid, src, facing, p):
        """在锥内且射线步进无遮挡时返回 True。"""
        rows = _validate_grid(grid)

        # 先用解析式粗筛，锥外/超半径直接不可见。
        if not self.contains(src, facing, p):
            return False

        sx, sy = _as_pair(src, "src", "src")
        px, py = _as_pair(p, "point", "point")

        dx = px - sx
        dy = py - sy
        dist = math.hypot(dx, dy)

        # 与光源重合：不可能被遮挡。
        if dist == 0.0:
            return True

        # 严格位于 (0, dist) 的采样点才参与遮挡判定：
        # 目标格本身不算遮挡物，距离 0 与距离 dist 的采样点都不算。
        n = int(math.ceil(dist / self.step))
        ux = dx / dist
        uy = dy / dist
        for i in range(1, n + 1):
            t = i * self.step
            if t <= 0.0 or t >= dist:
                continue
            cx = sx + ux * t
            cy = sy + uy * t
            if _cell_blocked(rows, cx, cy):
                return False
        return True


def _validate_grid(grid):
    """校验网格为规则二维非空序列，返回行表（不复制单元格）。"""
    if not isinstance(grid, (list, tuple)):
        raise SightConeError("grid.type", "grid 必须是二维序列", grid)
    if len(grid) == 0:
        raise SightConeError("grid.empty", "grid 不能为空", grid)
    width = None
    for row in grid:
        if not isinstance(row, (list, tuple)):
            raise SightConeError("grid.type", "grid 的每一行必须是序列", grid)
        if width is None:
            width = len(row)
            if width == 0:
                raise SightConeError("grid.empty", "grid 行宽不能为 0", grid)
        elif len(row) != width:
            raise SightConeError("grid.ragged", "grid 所有行必须等长", grid)
    return grid


def _cell_blocked(rows, x, y):
    """采样点 ``(x, y)`` 所在格子是否为遮挡物（非零）。"""
    h = len(rows)
    w = len(rows[0])
    ix = int(math.floor(x))
    iy = int(math.floor(y))
    if 0 <= iy < h and 0 <= ix < w:
        return bool(rows[iy][ix])
    # 网格之外没有障碍物。
    return False
