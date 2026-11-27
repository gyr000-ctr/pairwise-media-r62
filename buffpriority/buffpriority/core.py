"""buffpriority 核心 API（初始未实现，仅标准库）。"""


class BuffPriority:
    def apply(self, name, group, priority, mult):
        """施加"""
        raise NotImplementedError

    def active(self):
        """生效"""
        raise NotImplementedError

    def value(self):
        """总乘子"""
        raise NotImplementedError
