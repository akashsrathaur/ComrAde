"""Channels package for ComrAde."""

from __future__ import annotations

from comrade.channels.base import BaseChannel, ChannelHandler, ChannelMessage, ChannelStatus
from comrade.channels.gmail import GmailChannel
from comrade.channels.calendar import CalendarChannel
from comrade.core.registry import ChannelRegistry

__all__ = [
    "BaseChannel",
    "ChannelHandler",
    "ChannelMessage",
    "ChannelStatus",
    "GmailChannel",
    "CalendarChannel",
    "ChannelRegistry",
]


def create_channels_from_config(config, bus=None) -> dict:
    """Create channel instances from config."""
    channels = {}

    # Gmail
    gmail_cfg = getattr(config.channels, "gmail", None)
    if gmail_cfg and getattr(gmail_cfg, "enabled", False):
        channels["gmail"] = GmailChannel(
            credentials_path=getattr(gmail_cfg, "credentials_path", ""),
            token_path=getattr(gmail_cfg, "token_path", ""),
            user_id=getattr(gmail_cfg, "user_id", "me"),
            poll_interval=getattr(gmail_cfg, "poll_interval", 30),
            bus=bus,
        )

    # Calendar
    cal_cfg = getattr(config.channels, "calendar", None)
    if cal_cfg and getattr(cal_cfg, "enabled", False):
        channels["calendar"] = CalendarChannel(
            credentials_path=getattr(cal_cfg, "credentials_path", ""),
            token_path=getattr(cal_cfg, "token_path", ""),
            user_id=getattr(cal_cfg, "user_id", "primary"),
            poll_interval=getattr(cal_cfg, "poll_interval", 300),
            bus=bus,
        )

    return channels


def connect_all_channels(channels: dict) -> None:
    """Connect all channels."""
    for name, channel in channels.items():
        try:
            channel.connect()
            print(f"Connected channel: {name}")
        except Exception as e:
            print(f"Failed to connect channel {name}: {e}")


def disconnect_all_channels(channels: dict) -> None:
    """Disconnect all channels."""
    for name, channel in channels.items():
        try:
            channel.disconnect()
            print(f"Disconnected channel: {name}")
        except Exception as e:
            print(f"Error disconnecting channel {name}: {e}")