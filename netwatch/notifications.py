def build_notification_message(
    alert_type: str,
    event_type: str,
    ip_address: str
) -> str:

    if alert_type not in ("HIGH_LATENCY", "HIGH_PACKET_LOSS", "HOST_UNREACHABLE"):
        raise ValueError("Invalid alert type")
    if event_type not in ("TRIGGER", "RESOLVE"):
        raise ValueError("Invalid notification event type")
    messages = {
        "HIGH_LATENCY": {
            "TRIGGER": f"High latency detected on {ip_address}",
            "RESOLVE": f"Latency returned to normal on {ip_address}"
        },
        "HIGH_PACKET_LOSS": {
            "TRIGGER": f"High packet loss detected on {ip_address}",
            "RESOLVE": f"Packet loss returned to normal on {ip_address}"
        },
        "HOST_UNREACHABLE": {
            "TRIGGER": f"Host {ip_address} is unreachable",
            "RESOLVE": f"Host {ip_address} is reachable again"
        }
    }
    return messages[alert_type][event_type]