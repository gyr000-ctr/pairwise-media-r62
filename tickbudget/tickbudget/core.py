"""tickbudget 核心 API（初始未实现，仅标准库）。"""


class TickBudget:
    def __init__(self, frame_budget):
        """构造"""
        raise NotImplementedError

    def allocate(self, systems):
        """分配"""
        raise NotImplementedError

    def backlog(self):
        """欠账"""
        raise NotImplementedError
