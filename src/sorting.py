"""
sorting.py
Implementation of Divide-and-Conquer Sorting Algorithms:
1. Merge Sort (Guaranteed O(n log n), Stable)
2. Quick Sort (Average O(n log n), Partition-based)
Course: Design & Analysis of Algorithms (ETCCDA302)
"""

from typing import List, Callable, Any, Tuple
from src.models import Parcel


def default_parcel_key(parcel: Parcel) -> Tuple[float, int]:
    """
    Default prioritization policy:
    1. Earliest deadline first (ascending order of deadline_hours)
    2. Highest priority first (descending order of priority, hence -priority)
    """
    return (parcel.deadline_hours, -parcel.priority)


# ---------------------------------------------------------------------------
# MERGE SORT
# ---------------------------------------------------------------------------
def merge_sort(
    arr: List[Any],
    key: Callable[[Any], Any] = lambda x: x,
    reverse: bool = False
) -> List[Any]:
    """
    Stable Divide-and-Conquer Merge Sort.
    Time Complexity: Best = Average = Worst = O(n log n)
    Space Complexity: O(n) auxiliary space
    """
    if len(arr) <= 1:
        return list(arr)

    mid = len(arr) // 2
    left = merge_sort(arr[:mid], key=key, reverse=reverse)
    right = merge_sort(arr[mid:], key=key, reverse=reverse)

    return _merge(left, right, key=key, reverse=reverse)


def _merge(
    left: List[Any],
    right: List[Any],
    key: Callable[[Any], Any],
    reverse: bool
) -> List[Any]:
    merged = []
    i = j = 0

    while i < len(left) and j < len(right):
        left_val = key(left[i])
        right_val = key(right[j])

        # If reverse=False: take smaller first (ascending). If True: take larger first.
        condition = (left_val <= right_val) if not reverse else (left_val >= right_val)

        if condition:
            merged.append(left[i])
            i += 1
        else:
            merged.append(right[j])
            j += 1

    # Append remaining elements
    merged.extend(left[i:])
    merged.extend(right[j:])
    return merged


# ---------------------------------------------------------------------------
# QUICK SORT (3-Way Partition + Tail-Call Optimization)
# ---------------------------------------------------------------------------
def quick_sort(
    arr: List[Any],
    key: Callable[[Any], Any] = lambda x: x,
    reverse: bool = False
) -> List[Any]:
    """
    Divide-and-Conquer Quick Sort using median-of-three pivot selection,
    3-way partitioning (handles duplicate keys in O(n)), and tail-call
    iteration on the larger partition (guarantees O(log n) stack depth).

    Time Complexity:
      - Best / Average: O(n log n)
      - Worst: O(n^2) (mitigated by median-of-three and 3-way split)
    Space Complexity: O(log n) call stack space
    """
    arr_copy = list(arr)
    _quick_sort_helper(arr_copy, 0, len(arr_copy) - 1, key=key, reverse=reverse)
    return arr_copy


def _quick_sort_helper(
    arr: List[Any],
    low: int,
    high: int,
    key: Callable[[Any], Any],
    reverse: bool
) -> None:
    while low < high:
        lt, gt = _partition_3way(arr, low, high, key=key, reverse=reverse)
        # Recurse on smaller side first, loop on larger side to bound stack depth to O(log n)
        if (lt - low) < (high - gt):
            _quick_sort_helper(arr, low, lt - 1, key=key, reverse=reverse)
            low = gt + 1
        else:
            _quick_sort_helper(arr, gt + 1, high, key=key, reverse=reverse)
            high = lt - 1


def _partition_3way(
    arr: List[Any],
    low: int,
    high: int,
    key: Callable[[Any], Any],
    reverse: bool
) -> Tuple[int, int]:
    """3-way Dutch National Flag partitioning around median-of-three pivot."""
    mid = (low + high) // 2
    candidates = [
        (key(arr[low]), low),
        (key(arr[mid]), mid),
        (key(arr[high]), high),
    ]
    candidates.sort(key=lambda item: item[0])
    pivot_idx = candidates[1][1]

    arr[low], arr[pivot_idx] = arr[pivot_idx], arr[low]
    pivot_val = key(arr[low])

    lt = low
    gt = high
    i = low + 1

    while i <= gt:
        val_i = key(arr[i])
        if (val_i < pivot_val) if not reverse else (val_i > pivot_val):
            arr[lt], arr[i] = arr[i], arr[lt]
            lt += 1
            i += 1
        elif (val_i > pivot_val) if not reverse else (val_i < pivot_val):
            arr[i], arr[gt] = arr[gt], arr[i]
            gt -= 1
        else:
            i += 1

    return lt, gt


def prioritize_parcels(
    parcels: List[Parcel],
    algorithm: str = "merge_sort",
    criterion: str = "deadline_and_priority"
) -> List[Parcel]:
    """
    Wrapper to prioritize parcels using a specified algorithm and criterion.
    Criteria:
      - 'deadline_and_priority': earliest deadline first, tie-break by highest priority.
      - 'priority_only': highest priority first.
      - 'deadline_only': earliest deadline first.
    """
    if criterion == "deadline_and_priority":
        key = lambda p: (p.deadline_hours, -p.priority)
    elif criterion == "priority_only":
        key = lambda p: -p.priority
    elif criterion == "deadline_only":
        key = lambda p: p.deadline_hours
    else:
        raise ValueError(f"Unknown criterion: {criterion}")

    if algorithm == "merge_sort":
        return merge_sort(parcels, key=key)
    elif algorithm == "quick_sort":
        return quick_sort(parcels, key=key)
    else:
        raise ValueError(f"Unknown algorithm: {algorithm}. Use 'merge_sort' or 'quick_sort'.")
