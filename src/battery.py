"""Shared battery display and threshold policy."""


def percentage(reading):
    """Round to nearest percent, reserving 100 for a real full reading."""
    if reading is None:
        return None
    return 100 if reading == 100 else min(99, int(reading + 0.5))
