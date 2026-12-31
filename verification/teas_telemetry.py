"""Offline checks for a narrow profile of saved NETCONF interface replies.

A continuous interface delta is diagnostic only. There is deliberately no
conversion to per-operation drain evidence or reservation authorization.
"""
import re
from dataclasses import dataclass
from datetime import datetime
from xml.etree import ElementTree as ET

NC = "{urn:ietf:params:xml:ns:netconf:base:1.0}"
IF = "{urn:ietf:params:xml:ns:yang:ietf-interfaces}"


@dataclass(frozen=True)
class Reading:
    device: str
    interface: str
    direction: str
    discontinuity: datetime
    octets: int


def single(parent, tag):
    fields = parent.findall(tag)
    if len(fields) != 1:
        raise ValueError("missing or duplicate field: " + tag)
    return fields[0]


def parse_reply(xml, *, device, interface, direction, message_id):
    """Parse trusted offline samples. Device identity comes from the collector."""
    if not device or not interface or direction not in ("in", "out") or not message_id:
        raise ValueError("missing collection context")
    if not isinstance(xml, str) or len(xml) > 1_000_000 or "<!" in xml:
        raise ValueError("unsupported XML input")
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as exc:
        raise ValueError("malformed reply") from exc
    if (root.tag != NC+"rpc-reply" or root.get("message-id") != message_id
            or root.find(NC+"rpc-error") is not None):
        raise ValueError("incomplete or unmatched reply")
    interfaces = single(single(root, NC+"data"), IF+"interfaces")
    matches = [node for node in interfaces.findall(IF+"interface")
               if single(node, IF+"name").text == interface]
    if len(matches) != 1:
        raise ValueError("missing or ambiguous interface")
    stats = single(matches[0], IF+"statistics")
    value = single(stats, IF+direction+"-octets").text or ""
    if not re.fullmatch(r"[0-9]{1,20}", value) or int(value) >= 2**64:
        raise ValueError("invalid counter64")
    stamp = single(stats, IF+"discontinuity-time").text or ""
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", stamp):
        raise ValueError("only whole-second UTC fixtures are supported")
    return Reading(device, interface, direction, datetime.fromisoformat(stamp[:-1]+"+00:00"),
                   int(value))


def diagnostic_delta(before, after):
    """Assumes ordered samples and no undetected wrap or reset."""
    if (before.device, before.interface, before.direction, before.discontinuity) != (
            after.device, after.interface, after.direction, after.discontinuity):
        raise ValueError("scope or discontinuity changed")
    if after.octets < before.octets:
        raise ValueError("unresolved reset or wrap")
    return after.octets - before.octets
