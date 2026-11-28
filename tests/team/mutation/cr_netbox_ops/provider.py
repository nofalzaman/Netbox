"""Cosmic Ray operator provider with business-rule mutation operators for the NetBox placement module."""
import parso
from cosmic_ray.operators.operator import Example, Operator

RULE_WORDS = ('u_height', 'starting_unit', 'position', 'units')


class HalfUnitGranularity(Operator):
    """BR-5 (position granularity): changes the 0.5U step literal to 1U (index 0) or 0.25U (index 1)."""
    REPLACEMENTS = ('1', '0.25')

    def mutation_positions(self, node):
        if isinstance(node, parso.python.tree.Number) and node.value in ('0.5', '.5'):
            for _ in self.REPLACEMENTS:
                yield (node.start_pos, node.end_pos)

    def mutate(self, node, index):
        return parso.python.tree.Number(' ' + self.REPLACEMENTS[index], node.start_pos)

    @classmethod
    def examples(cls):
        return (Example('x = 0.5', 'x = 1'), Example('x = 0.5', 'x = 0.25', occurrence=1))


class DropBlockingCondition(Operator):
    """BR-2 (placement decision): in an 'or' chain that mentions rack_face / is_full_depth, replaces one operand
    with False so that operand can no longer block a unit (kills the independent effect of each condition)."""

    def _applies(self, node):
        if node.type != 'or_test':
            return False
        code = node.get_code()
        return 'rack_face' in code or 'is_full_depth' in code

    def mutation_positions(self, node):
        if self._applies(node):
            for operand in node.children[0::2]:
                yield (operand.start_pos, operand.end_pos)

    def mutate(self, node, index):
        node.children[index * 2] = parso.parse(' False')
        return node

    @classmethod
    def examples(cls):
        return (Example('x = rack_face is None or d.face == rack_face', 'x = False or d.face == rack_face'),)


class RuleBoundaryShift(Operator):
    """BR-1/BR-3 (height and position limits): relaxes or tightens a comparison that involves u_height,
    starting_unit, position or units (> <-> >=, < <-> <=)."""
    SWAP = {'>': '>=', '>=': '>', '<': '<=', '<=': '<'}

    def _points(self, node):
        if node.type != 'comparison':
            return
        if not any(w in node.get_code() for w in RULE_WORDS):
            return
        for i, op in enumerate(node.children[1::2]):
            if op.get_code().strip() in self.SWAP:
                yield i, op

    def mutation_positions(self, node):
        for _, op in self._points(node):
            yield (op.start_pos, op.end_pos)

    def mutate(self, node, index):
        i, op = list(self._points(node))[index]
        node.children[i * 2 + 1] = parso.parse(' ' + self.SWAP[op.get_code().strip()])
        return node

    @classmethod
    def examples(cls):
        return (Example('x = rack.u_height > 5', 'x = rack.u_height >= 5'),)


_OPERATORS = {c.__name__: c for c in (HalfUnitGranularity, DropBlockingCondition, RuleBoundaryShift)}


class Provider:
    def __iter__(self):
        return iter(_OPERATORS)

    def __getitem__(self, name):
        return _OPERATORS[name]
