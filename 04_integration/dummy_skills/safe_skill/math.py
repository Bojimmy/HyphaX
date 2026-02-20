def calculate_square_root(n: float) -> float:
    """Calculates the square root of a number."""
    if n < 0:
        raise ValueError("Cannot calculate square root of a negative number.")
    return n ** 0.5
