import json
import socket
import time

from sync.constants import PROTOCOL_VERSION
from sync.discovery import Discovery, PeerRegistry, hello_message, parse_hello


def free_udp_port():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def wait_for(predicate, timeout=5.0):
    end = time.time() + timeout
    while time.time() < end:
        if predicate():
            return True
        time.sleep(0.02)
    return False


def test_hello_round_trip():
    hello = hello_message("alice-pc", 1, 9100, "alice-host")
    assert hello == {
        "type": "HELLO",
        "node_id": "alice-pc",
        "hostname": "alice-host",
        "network_id": 1,
        "tcp_port": 9100,
        "protocol": PROTOCOL_VERSION,
    }
    data = json.dumps(hello).encode()
    assert parse_hello(data, ("192.168.1.20", 50000), "bob-laptop", 1) == ("192.168.1.20", 9100)


def test_parse_hello_rejects_bad_datagrams():
    good = hello_message("alice-pc", 1, 9100, "h")
    data = json.dumps(good).encode()
    assert parse_hello(data, ("1.2.3.4", 1), "alice-pc", 1) is None
    assert parse_hello(data, ("1.2.3.4", 1), "bob-laptop", 2) is None
    assert parse_hello(b"{oops", ("1.2.3.4", 1), "bob-laptop", 1) is None
    assert parse_hello(json.dumps({**good, "type": "NOPE"}).encode(), ("1.2.3.4", 1), "bob-laptop", 1) is None
    assert parse_hello(json.dumps({**good, "tcp_port": 0}).encode(), ("1.2.3.4", 1), "bob-laptop", 1) is None
    assert parse_hello(json.dumps({**good, "tcp_port": "9100"}).encode(), ("1.2.3.4", 1), "bob-laptop", 1) is None
    assert parse_hello(json.dumps({**good, "protocol": 99}).encode(), ("1.2.3.4", 1), "bob-laptop", 1) is None
    assert parse_hello(json.dumps([1, 2]).encode(), ("1.2.3.4", 1), "bob-laptop", 1) is None


def test_registry_expires_stale_peers():
    reg = PeerRegistry()
    reg.seen(("10.0.0.5", 9100), now=100.0)
    reg.seen(("10.0.0.6", 9100), now=100.0)
    reg.seen(("10.0.0.6", 9100), now=110.0)
    assert reg.active(now=111.0, timeout=15.0) == [("10.0.0.5", 9100), ("10.0.0.6", 9100)]
    assert reg.prune(now=116.0, timeout=15.0) == [("10.0.0.5", 9100)]
    assert reg.active(now=116.0, timeout=15.0) == [("10.0.0.6", 9100)]


def test_discovery_finds_the_other_node():
    port_a, port_b = free_udp_port(), free_udp_port()
    a = Discovery(node_id="alice-pc", network_id=1, tcp_port=9100, port=port_a,
                  target=("127.0.0.1", port_b), interval=0.05, timeout=5.0)
    b = Discovery(node_id="bob-laptop", network_id=1, tcp_port=9101, port=port_b,
                  target=("127.0.0.1", port_a), interval=0.05, timeout=5.0)
    a.start()
    b.start()
    try:
        assert wait_for(lambda: ("127.0.0.1", 9101) in a.targets())
        assert wait_for(lambda: ("127.0.0.1", 9100) in b.targets())
    finally:
        a.stop()
        b.stop()


def test_discovery_finds_a_node_on_the_same_machine():
    # A LAN broadcast is not looped back to the sending host, so same-machine
    # nodes only meet through the loopback broadcast 127.255.255.255.
    port = free_udp_port()
    a = Discovery(node_id="alice-pc", network_id=1, tcp_port=9100, port=port,
                  target=("255.255.255.255", port), interval=0.05, timeout=5.0)
    b = Discovery(node_id="bob-laptop", network_id=1, tcp_port=9101, port=port,
                  target=("255.255.255.255", port), interval=0.05, timeout=5.0)
    a.start()
    b.start()
    try:
        assert wait_for(lambda: ("127.0.0.1", 9101) in a.targets())
        assert wait_for(lambda: ("127.0.0.1", 9100) in b.targets())
    finally:
        a.stop()
        b.stop()
