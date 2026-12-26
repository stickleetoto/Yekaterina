"""Count the operations of src/operations.rs by family.

Which operations there must be is checked by static_audit_v15.py.
"""
from collections import Counter

from operation_table import opcodes

ops = opcodes()
if len(set(ops)) != len(ops):
    raise SystemExit("FAIL: an operation is in the table twice")
print(f"total={len(ops)}")
for family, count in sorted(Counter(op.split(".", 1)[0] for op in ops).items()):
    print(f"{family:8s} {count:4d}")
