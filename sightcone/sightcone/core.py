"""sightcone 核心 API（初始未实现，仅标准库）。"""


class SightCone:
    def __init__(self, half_angle, radius, step):
        """构造"""
        raise NotImplementedError

    def contains(self, src, facing, p):
        """是否在锥内"""
        raise NotImplementedError

    def visible(self, grid, src, facing, p):
        """是否可见"""
        raise NotImplementedError
