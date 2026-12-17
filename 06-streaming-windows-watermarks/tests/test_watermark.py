from streamwin.watermark import NEG_INF, BoundedOutOfOrderness, PartitionedWatermark


def test_bounded_watermark_follows_max_ts():
    w = BoundedOutOfOrderness(5)
    assert w.current() == NEG_INF
    assert w.observe(20) == 15
    assert w.observe(10) == 15  # out-of-order event does not move it back
    assert w.observe(30) == 25


def test_partitioned_watermark_is_min_of_partitions():
    w = PartitionedWatermark(0)
    w.observe(0, 100)
    assert w.observe(1, 40) == 40


def test_idle_partition_is_ignored():
    w = PartitionedWatermark(0)
    w.observe(0, 100)
    w.observe(1, 40)
    w.mark_idle(1)
    assert w.current() == 100
    assert w.observe(1, 50) == 50  # active again
