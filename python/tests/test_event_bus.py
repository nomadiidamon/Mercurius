import pytest
import threading

from Mercurius import Event, EventBus
from helpers import Collector
from helpers import TIMEOUT


def test_fifo_default_queue(bus):
    c = Collector(10)
    bus.subscribe("T", c)
    for i in range(10):
        bus.publish(Event("T", {"value": i}))
    assert c.wait()
    assert c.received == list(range(10))


def test_callable_subscriber(bus):
    c = Collector(1)
    bus.subscribe("T", c.on_event)
    bus.publish(Event("T", {"value": 1}))
    assert c.wait()


def test_invalid_subscriber_rejected(bus):
    with pytest.raises(TypeError):
        bus.subscribe("T", object())


def test_only_matching_type_delivered(bus):
    c = Collector(1)
    bus.subscribe("A", c)
    bus.publish(Event("B", {"value": 0}))
    bus.publish(Event("A", {"value": 1}))
    assert c.wait()
    assert c.received == [1]


def test_multiple_subscribers_same_type(bus):
    a, b = Collector(3), Collector(3)
    bus.subscribe("T", a)
    bus.subscribe("T", b)
    for i in range(3):
        bus.publish(Event("T", {"value": i}))
    assert a.wait() and b.wait()
    assert a.received == b.received == [0, 1, 2]


def test_multiple_event_types_separate_subscribers(bus):
    a, b = Collector(1), Collector(1)
    bus.subscribe("A", a)
    bus.subscribe("B", b)
    bus.publish(Event("A", {"value": "a"}))
    bus.publish(Event("B", {"value": "b"}))
    assert a.wait() and b.wait()
    assert a.received == ["a"] and b.received == ["b"]


def test_custom_queue_independent_fifo(bus):
    q = bus.create_queue()
    a, b = Collector(5), Collector(5)
    bus.subscribe("T", a)
    bus.subscribe("T", b, queue=q)
    for i in range(5):
        bus.publish(Event("T", {"value": i}))
    assert a.wait() and b.wait()
    assert a.received == b.received == list(range(5))


def test_multiple_custom_queues(bus):
    queues = [bus.create_queue() for _ in range(3)]
    cs = [Collector(4) for _ in queues]
    for q, c in zip(queues, cs):
        bus.subscribe("T", c, queue=q)
    for i in range(4):
        bus.publish(Event("T", {"value": i}))
    for c in cs:
        assert c.wait()
        assert c.received == [0, 1, 2, 3]


def test_foreign_queue_rejected(bus):
    other = EventBus()
    try:
        with pytest.raises(ValueError):
            bus.subscribe("T", Collector(), queue=other.create_queue())
    finally:
        other.shutdown()


def test_publish_returns_accepting_queue_count(bus):
    bus.create_queue()
    assert bus.publish(Event("T")) == 2


def test_queue_names_and_listing(bus):
    q = bus.create_queue(name="audit")
    assert q.name.endswith("/audit")
    assert bus.queues == (bus.default_queue, q)


def test_independent_buses_do_not_share_state():
    a, b = EventBus("a"), EventBus("b")
    try:
        ca, cb = Collector(1), Collector(1)
        a.subscribe("T", ca)
        b.subscribe("T", cb)
        a.publish(Event("T", {"value": "from-a"}))
        assert ca.wait()
        assert cb.received == []
        assert a.name == "a" and b.name == "b"
    finally:
        a.shutdown()
        b.shutdown()


def test_stats(bus):
    bus.create_queue(name="extra")
    s = bus.stats()
    assert s["running"] and len(s["queues"]) == 2


def test_create_queue_on_stopped_bus_does_not_start_it():
    bus = EventBus()
    bus.stop()
    queue = bus.create_queue()
    assert not queue.is_running
    assert bus.publish(Event("T")) == 0
    bus.start()
    assert queue.is_running
    bus.shutdown()


def test_subscribe_wins_lock_before_shutdown(bus, monkeypatch):
    entered = threading.Event()
    release = threading.Event()
    original = bus.default_queue.subscribe

    def paused_subscribe(event_types, subscriber):
        entered.set()
        assert release.wait(TIMEOUT)
        return original(event_types, subscriber)

    monkeypatch.setattr(bus.default_queue, "subscribe", paused_subscribe)
    result = {}

    def subscribe():
        result["subscription"] = bus.subscribe("T", Collector())

    subscribe_thread = threading.Thread(target=subscribe)
    subscribe_thread.start()
    assert entered.wait(TIMEOUT)

    shutdown_thread = threading.Thread(target=bus.shutdown)
    shutdown_thread.start()
    release.set()
    subscribe_thread.join(TIMEOUT)
    shutdown_thread.join(TIMEOUT)

    assert not subscribe_thread.is_alive()
    assert not shutdown_thread.is_alive()
    assert not result["subscription"].active


def test_start_wins_lock_before_shutdown(bus, monkeypatch):
    bus.stop()
    entered = threading.Event()
    release = threading.Event()
    original = bus.default_queue.start

    def paused_start():
        entered.set()
        assert release.wait(TIMEOUT)
        return original()

    monkeypatch.setattr(bus.default_queue, "start", paused_start)
    start_thread = threading.Thread(target=bus.start)
    start_thread.start()
    assert entered.wait(TIMEOUT)

    shutdown_thread = threading.Thread(target=bus.shutdown)
    shutdown_thread.start()
    release.set()
    start_thread.join(TIMEOUT)
    shutdown_thread.join(TIMEOUT)

    assert not start_thread.is_alive()
    assert not shutdown_thread.is_alive()
    assert bus.is_closed
