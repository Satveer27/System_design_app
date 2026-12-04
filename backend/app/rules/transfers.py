TRANSFER_COST_POINTS = 4


def count_transfers(squad_ids: set[int], plan_ids: set[int]) -> int:
    """Players in the Plan who are not in the squad."""
    return len(plan_ids - squad_ids)


def transfer_cost(count: int, free: int) -> int:
    """Points lost: 4 for each transfer beyond the free ones."""
    return max(0, count - free) * TRANSFER_COST_POINTS
