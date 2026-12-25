"""Check Windows virtual desktop visibility for reading pop-ups (inspired by trackerV3/V4)."""

from __future__ import annotations

from backend.settings import Settings

try:
    from pyvda import VirtualDesktop

    HAS_PYVDA = True
except ImportError:
    VirtualDesktop = None  # type: ignore[assignment]
    HAS_PYVDA = False


class DesktopVisibilityGuard:
    """Single responsibility: check whether pop-ups may be shown on the active desktop."""

    def get_current_desktop_number(self) -> int | None:
        """Return the 1-indexed Windows virtual desktop number, or None if unavailable."""
        if not HAS_PYVDA or VirtualDesktop is None:
            return None
        try:
            return int(VirtualDesktop.current().number)
        except Exception:
            return None

    def is_target_desktop_active(self, settings: Settings) -> bool:
        """Check against the configured reading_virtual_desktop_number using pyvda."""
        if not settings.hide_popups_on_other_desktops:
            return True
        target = settings.reading_virtual_desktop_number
        if target is None:
            return True
        current = self.get_current_desktop_number()
        if current is None:
            # If pyvda cannot query the desktop, avoid permanently hiding the tracker.
            return True
        return current == int(target)

    def is_allowed(
        self,
        settings: Settings,
        active_desktop_id: str | None,
    ) -> bool:
        """String-ID check retained for explicit desktop ID matching."""
        if not settings.hide_popups_on_other_desktops:
            return True
        if not settings.reading_virtual_desktop_id:
            return True
        if not active_desktop_id:
            return False
        return (
            active_desktop_id.strip().lower()
            == settings.reading_virtual_desktop_id.strip().lower()
        )
