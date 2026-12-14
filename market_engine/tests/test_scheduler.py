from threading import Event

from market_engine.app.scheduler.loop import _maintain_lease_heartbeat


def test_heartbeat_rejection_stops_the_worker():
    class LostLease:
        def heartbeat(self):
            return False

    stop_event = Event()
    _maintain_lease_heartbeat(LostLease(), stop_event, interval=0)

    assert stop_event.is_set()
