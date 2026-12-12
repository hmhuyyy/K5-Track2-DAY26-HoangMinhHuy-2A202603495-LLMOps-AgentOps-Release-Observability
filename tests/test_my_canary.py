"""(Bonus B1) Unit tests cho StickyRouter — kiểm tra tính sticky theo session và drain khi abort."""

from lab.canary import StickyRouter


def _find_session_in_range(router: StickyRouter, low: int, high: int) -> str:
    """Tìm một session_id có bucket nằm trong [low, high)."""
    for i in range(10000):
        sid = f"ticket-{i}"
        if low <= router.bucket(sid) < high:
            return sid
    raise RuntimeError("Không tìm được session phù hợp")


def test_existing_session_stays_stable_when_canary_percent_increases():
    """Tăng tỉ lệ canary 5% -> 25% -> 50% không được đổi bundle của session đang mở.

    Test này sẽ FAIL nếu `assign` bốc thăm lại theo `canary_percent` hiện tại ở mỗi lượt.
    """
    router = StickyRouter(salt="logix")
    router.set_percent(5)

    # Session có bucket trong [10, 20): ở mức 5% được gán 'stable'
    sid_mid = _find_session_in_range(router, 10, 20)
    assert router.assign(sid_mid) == "stable"

    # Tăng canary lên 25% rồi 50%: session đang mở vẫn phải giữ nguyên 'stable'
    router.set_percent(25)
    assert router.assign(sid_mid) == "stable"
    router.set_percent(50)
    assert router.assign(sid_mid) == "stable"

    # Nhưng một session MỚI cùng khoảng bucket [10, 20) sẽ vào 'canary'
    sid_new = next(
        f"ticket-new-{i}"
        for i in range(10000)
        if 10 <= router.bucket(f"ticket-new-{i}") < 20
    )
    assert router.assign(sid_new) == "canary"


def test_abort_routes_new_sessions_to_stable_and_drains_canary_sessions_smoothly():
    """Sau khi abort(): canary_percent về 0, session mới luôn đi stable,
    còn session canary đang mở vẫn giữ cohort cũ cho tới khi end_session() và được trả về theo thứ tự tăng dần.
    """
    router = StickyRouter(salt="logix")
    router.set_percent(50)

    c1 = _find_session_in_range(router, 0, 20)
    c2 = _find_session_in_range(router, 20, 45)
    s1 = _find_session_in_range(router, 60, 99)

    assert router.assign(c2) == "canary"
    assert router.assign(c1) == "canary"
    assert router.assign(s1) == "stable"

    draining = router.abort()
    assert router.aborted is True
    assert router.canary_percent == 0
    assert draining == sorted([c1, c2])

    # Session đang ở canary vẫn sticky trong quá trình drain
    assert router.assign(c1) == "canary"
    assert router.assign(c2) == "canary"

    # Session mới (kể cả có bucket nhỏ nhất = 0..4) phải đi stable
    new_low = _find_session_in_range(router, 0, 5)
    assert router.assign(new_low) == "stable"

    # Sau khi kết thúc session c1, nếu mở lại với cùng id thì đã là session mới -> stable
    router.end_session(c1)
    assert router.assign(c1) == "stable"


def test_abort_blocks_new_canary_even_if_percent_changed_later():
    """Một khi đã aborted, không thể âm thầm nhận canary mới chỉ bằng set_percent."""
    router = StickyRouter(salt="logix")
    router.set_percent(100)
    router.abort()
    router.set_percent(100)

    sid = _find_session_in_range(router, 0, 5)
    assert router.assign(sid) == "stable"
