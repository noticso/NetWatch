import sqlite3

from .database import (
    create_alert,
    create_notification,
    get_active_alert_id,
    get_alert_state,
    get_host_by_id,
    resolve_alert,
    upsert_alert_state,
)
from .notifications import build_notification_message

ALERT_SEVERITIES = {
    "HIGH_LATENCY": "WARNING",
    "HIGH_PACKET_LOSS": "WARNING",
    "HOST_UNREACHABLE": "CRITICAL",
}


def evaluate_alert_rules(
    statistics: dict,
    latency_threshold: float = 100.0,
    packet_loss_threshold: float = 25.0,
) -> dict[str, bool | None]:
    res: dict[str, bool | None] = {}
    if statistics["rtt_avg"] is None:
        res["HIGH_LATENCY"] = None
    else:
        res["HIGH_LATENCY"] = statistics["rtt_avg"] > latency_threshold
    res["HIGH_PACKET_LOSS"] = statistics["packet_loss"] >= packet_loss_threshold
    res["HOST_UNREACHABLE"] = statistics["packet_loss"] == 100
    return res


def calculate_next_state(
    state: str,
    failure_count: int,
    recovery_count: int,
    is_anomaly: bool | None,
    failure_threshold: int = 3,
    recovery_threshold: int = 3,
) -> dict:
    if failure_threshold <= 0:
        raise ValueError("Failure threshold must be greater than zero")
    if recovery_threshold <= 0:
        raise ValueError("Recovery threshold must be greater than zero")
    if state not in ("NORMAL", "PENDING", "FIRING"):
        raise ValueError("Invalid alert state")
    res = {}
    if state in ("NORMAL", "PENDING"):
        if is_anomaly:
            failure_count += 1
            if failure_count >= failure_threshold:
                res = {"state": "FIRING", "failure_count": 0, "recovery_count": 0}
            else:
                res = {
                    "state": "PENDING",
                    "failure_count": failure_count,
                    "recovery_count": 0,
                }
        else:
            res = {"state": "NORMAL", "failure_count": 0, "recovery_count": 0}
    elif state == "FIRING":
        if is_anomaly is False:
            recovery_count += 1
            if recovery_count >= recovery_threshold:
                res = {"state": "NORMAL", "failure_count": 0, "recovery_count": 0}
            else:
                res = {
                    "state": "FIRING",
                    "failure_count": 0,
                    "recovery_count": recovery_count,
                }
        else:
            res = {"state": "FIRING", "failure_count": 0, "recovery_count": 0}
    return res


def get_alert_event(previous_state: str, next_state: str) -> str | None:
    if previous_state in ("NORMAL", "PENDING") and next_state == "FIRING":
        return "TRIGGER"
    elif previous_state == "FIRING" and next_state == "NORMAL":
        return "RESOLVE"
    else:
        return None


def get_default_alert_state() -> dict:
    return {"state": "NORMAL", "failure_count": 0, "recovery_count": 0}


def get_alert_severity(alert_type: str) -> str:
    if alert_type in ALERT_SEVERITIES:
        return ALERT_SEVERITIES[alert_type]
    else:
        raise ValueError("Invalid alert type")


def process_alert_rule(
    connection: sqlite3.Connection,
    host_id: int,
    alert_type: str,
    is_anomaly: bool | None,
    timestamp: str,
    failure_threshold: int = 3,
    recovery_threshold: int = 3,
) -> str | None:
    current_state = get_alert_state(connection, host_id, alert_type)
    if current_state is None:
        current_state = get_default_alert_state()
    next_state = calculate_next_state(
        current_state["state"],
        current_state["failure_count"],
        current_state["recovery_count"],
        is_anomaly,
        failure_threshold,
        recovery_threshold,
    )
    event = get_alert_event(current_state["state"], next_state["state"])
    if event is not None:
        if event == "TRIGGER":
            alert_id = create_alert(
                connection,
                host_id,
                alert_type,
                get_alert_severity(alert_type),
                timestamp,
            )
        elif event == "RESOLVE":
            active_alert_id = get_active_alert_id(connection, host_id, alert_type)
            if active_alert_id is None:
                raise RuntimeError("Active alert not found")
            alert_id = active_alert_id
            res_alert = resolve_alert(connection, host_id, alert_type, timestamp)
            if res_alert is False:
                raise RuntimeError("Failed to resolve active alert")
        host = get_host_by_id(connection, host_id)
        if host is None:
            raise RuntimeError("Host not found")
        message = build_notification_message(alert_type, event, host["ip_address"])
        create_notification(connection, alert_id, event, message, timestamp)
    upsert_alert_state(
        connection,
        host_id,
        alert_type,
        next_state["state"],
        next_state["failure_count"],
        next_state["recovery_count"],
    )
    return event


def process_alerts(
    connection: sqlite3.Connection,
    host_id: int,
    statistics: dict,
    timestamp: str,
    latency_threshold: float = 100.0,
    packet_loss_threshold: float = 25.0,
    failure_threshold: int = 3,
    recovery_threshold: int = 3,
) -> list[dict]:
    rules = evaluate_alert_rules(statistics, latency_threshold, packet_loss_threshold)
    events = []
    for alert_type, is_anomaly in rules.items():
        event = process_alert_rule(
            connection,
            host_id,
            alert_type,
            is_anomaly,
            timestamp,
            failure_threshold,
            recovery_threshold,
        )
        if event is not None:
            events.append({"alert_type": alert_type, "event": event})
    return events
