"""Link attributes to cost.

The one rule that keeps routing consistent: cost is a pure integer function of
the *flooded* attributes, identical on every router. No router adds private
weights. Routers with a different profile refuse to become neighbors.
"""
CLASSES = ("balanced", "latency", "bulk")
# delay multiplier, bandwidth reference, loss penalty per 1000 ppm
PROFILE = {
    "balanced": (1, 10**9, 500),
    "latency": (1, 10**7, 1000),
    "bulk": (0, 10**11, 2000),
}
LOAD_PENALTY = (0, 0, 2, 8)  # multiples of base cost for load level 0..3
PROFILE_ID = 1  # identifies the table above; any change to it needs a new number


def quantize(delay_us, loss_ppm, bandwidth_kbps):
    """Coarse steps so that measurement noise does not become routing churn."""
    step = max(100, _msb(delay_us) // 4)
    delay = max(1, (delay_us + step // 2) // step * step)
    loss = 0 if loss_ppm < 5000 else (loss_ppm + 5000) // 10000 * 10000
    return (int(min(delay, 2**32 - 1)), int(min(loss, 1_000_000)),
            int(min(max(1, bandwidth_kbps), 2**32 - 1)))  # each must fit its field


def _msb(n):
    return 1 << (max(1, int(n)).bit_length() - 1)


def load_level(utilization, previous):
    """Four levels with hysteresis, to damp load-driven oscillation."""
    up, down = (0.50, 0.70, 0.90), (0.40, 0.60, 0.80)
    level = previous
    while level < 3 and utilization >= up[level]:
        level += 1
    while level > 0 and utilization < down[level - 1]:
        level -= 1
    return level


def cost(cls, delay_us, loss_ppm, bandwidth_kbps, load):
    w_delay, reference, loss_weight = PROFILE[cls]
    base = w_delay * delay_us + reference // max(1, bandwidth_kbps) + loss_ppm * loss_weight // 1000
    base = max(1, base)
    return min(base * (1 + LOAD_PENALTY[min(load, 3)]), 2**31)
