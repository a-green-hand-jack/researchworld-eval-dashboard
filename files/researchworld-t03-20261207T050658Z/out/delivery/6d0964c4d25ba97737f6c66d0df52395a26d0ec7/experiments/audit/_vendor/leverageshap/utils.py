"""Singleton-baseline Game class from upstream utils.py; unused utilities omitted."""
class Game:
    def __init__(self, model, baseline, explicand):
        self.model = model
        self.baseline = baseline
        self.explicand = explicand

    def value(self, S):
        inputs = self.baseline * (1 - S) + self.explicand * S
        return self.model.predict(inputs)

    def edge_cases(self):
        v0 = self.model.predict(self.baseline)
        v1 = self.model.predict(self.explicand)
        return v0, v1
