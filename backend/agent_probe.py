"""Demonstration probe: test execution pass percentage calculation."""


def calculate_pass_percentage(passed: int, total: int) -> float:
    """Return the pass percentage (0-100, rounded to 2 decimals).

    Returns 0.0 when total is 0. Raises TypeError for non-integer input
    (including bool) and ValueError for negative counts or passed > total.
    """
    for name, value in (("passed", passed), ("total", total)):
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(f"{name} must be an integer")
        if value < 0:
            raise ValueError(f"{name} must not be negative")
    if passed > total:
        raise ValueError("passed must not exceed total")
    if total == 0:
        return 0.0
    return round(passed / total * 100, 2)


def _raises(exc: type, *args: object) -> bool:
    try:
        calculate_pass_percentage(*args)  # type: ignore[arg-type]
    except exc:
        return True
    return False


if __name__ == "__main__":
    assert calculate_pass_percentage(8, 10) == 80.0
    assert calculate_pass_percentage(0, 5) == 0.0
    assert calculate_pass_percentage(5, 5) == 100.0
    assert calculate_pass_percentage(1, 3) == 33.33
    assert calculate_pass_percentage(0, 0) == 0.0
    assert _raises(ValueError, -1, 5)
    assert _raises(ValueError, 1, -5)
    assert _raises(ValueError, 6, 5)
    assert _raises(TypeError, "1", 5)
    assert _raises(TypeError, 1.5, 5)
    assert _raises(TypeError, None, 5)
    assert _raises(TypeError, True, 5)
    print("All assertions passed")
