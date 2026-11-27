"""lootpity 核心 API（初始未实现，仅标准库）。"""


class LootPity:
    def __init__(self, base, pity_n, step):
        """构造"""
        raise NotImplementedError

    def probability(self, counter):
        """当前概率"""
        raise NotImplementedError

    def pull(self, seed_state):
        """抽一次"""
        raise NotImplementedError

    def counter(self):
        """计数"""
        raise NotImplementedError
