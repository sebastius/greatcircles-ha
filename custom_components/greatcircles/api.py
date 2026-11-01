"""Client for the leddriver3d web interface used by the Great Circles lamp.

The firmware (github.com/brainsmoke/leddriver3d, firmware/esp32/fs) has no
JSON API.  Its state is the HTML form tree served at ``GET /`` and every
control is changed with a form ``POST`` to that control's path, e.g.
``POST /brightness`` with ``value=0.5``.  A POST is accepted when it carries
either a valid CSRF token (from the page + cookie) or an ``X-API-Key`` header
matching the configured key.  The lamp always answers with a redirect to ``/``.

There is no "select animation" call: only ``/next`` and ``/previous``.  The
animation list is therefore discovered once by cycling through it (``scan``).
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from html.parser import HTMLParser
import logging
from typing import Any

import aiohttp

from .const import PATH_NEXT, PATH_OFF, PATH_ON, PATH_PREVIOUS

_LOGGER = logging.getLogger(__name__)

TIMEOUT = aiohttp.ClientTimeout(total=10)
MAX_ANIMATIONS = 64


class LampError(Exception):
    """Lamp could not be reached or answered unexpectedly."""


class LampAuthError(LampError):
    """Lamp ignored our commands (wrong API key / CSRF token)."""


@dataclass
class Control:
    """One form on the lamp page."""

    path: str
    kind: str  # "slider", "color", "multiple_choice" or "action"
    caption: str | None = None
    value: Any = None
    min: float | None = None
    max: float | None = None
    step: float | None = None
    choices: list[str] = field(default_factory=list)
    enabled: bool = True

    def as_dict(self) -> dict[str, Any]:
        """Static description, stored in the config entry."""
        return {
            "path": self.path,
            "kind": self.kind,
            "caption": self.caption,
            "min": self.min,
            "max": self.max,
            "step": self.step,
            "choices": self.choices,
        }


@dataclass
class LampState:
    """Parsed lamp page."""

    is_on: bool
    animation: str | None  # firmware key (caption lowercased), None when off
    animation_caption: str | None
    controls: dict[str, Control]
    csrf: str | None = None


class _PageParser(HTMLParser):
    """Turn the configform HTML (see configform.py) into Controls."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.controls: dict[str, Control] = {}
        self.animation_caption: str | None = None
        self.csrf: str | None = None
        self._div_stack: list[bool] = []  # True for the select_group div
        self._in_select = False
        self._form: Control | None = None
        self._capture: str | None = None
        self._text = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = dict(attrs)
        classes = (a.get("class") or "").split()
        if tag == "div":
            is_select = "select_group" in classes
            self._div_stack.append(is_select)
            if is_select:
                self._in_select = True
        elif tag == "h2" and self._in_select and self.animation_caption is None:
            self._start_capture("h2")
        elif tag == "form":
            self._form = Control(path=a.get("action") or "", kind=classes[0] if classes else "")
        elif self._form is None:
            return
        elif tag == "h4":
            self._start_capture("h4")
        elif tag == "input":
            self._handle_input(a)
        elif tag == "button" and a.get("name") == "value":
            if "disabled" in a:
                self._form.value = len(self._form.choices)
            self._start_capture("button")

    def _handle_input(self, a: dict[str, str | None]) -> None:
        form = self._form
        assert form is not None
        kind = a.get("type")
        if a.get("name") == "csrf":
            self.csrf = a.get("value")
        elif kind == "submit" and form.kind == "action":
            form.caption = a.get("value")
            form.enabled = "disabled" not in a
        elif kind == "range":
            form.min = _num(a.get("min"))
            form.max = _num(a.get("max"))
            form.step = _num(a.get("step"))
            form.value = _num(a.get("value"))
        elif kind == "color":
            form.value = a.get("value")

    def _start_capture(self, what: str) -> None:
        self._capture = what
        self._text = ""

    def handle_data(self, data: str) -> None:
        if self._capture:
            self._text += data

    def handle_endtag(self, tag: str) -> None:
        if tag == self._capture:
            text = self._text.strip()
            if tag == "h2":
                self.animation_caption = text
            elif tag == "h4" and self._form:
                self._form.caption = text
            elif tag == "button" and self._form:
                self._form.choices.append(text)
            self._capture = None
        if tag == "div" and self._div_stack:
            if self._div_stack.pop():
                self._in_select = False
        elif tag == "form" and self._form is not None:
            if self._form.kind in ("slider", "color", "multiple_choice", "action"):
                self.controls[self._form.path] = self._form
            self._form = None


def _num(s: str | None) -> float | None:
    try:
        return float(s) if s is not None else None
    except ValueError:
        return None


def parse_page(html: str) -> LampState:
    """Parse the lamp root page."""
    parser = _PageParser()
    parser.feed(html)
    parser.close()
    controls = parser.controls
    if PATH_ON not in controls or PATH_OFF not in controls:
        raise LampError("Page does not look like a leddriver3d lamp")
    is_on = not controls[PATH_ON].enabled
    caption = parser.animation_caption if is_on else None
    return LampState(
        is_on=is_on,
        animation=caption.lower() if caption else None,
        animation_caption=caption,
        controls=controls,
        csrf=parser.csrf,
    )


class GreatCirclesLamp:
    """Talks to one lamp."""

    def __init__(self, session: aiohttp.ClientSession, host: str, api_key: str | None) -> None:
        self._session = session
        host = host.strip().rstrip("/")
        self._base = host if "://" in host else f"http://{host}"
        self._api_key = api_key or None
        self._csrf: str | None = None
        # The ESP32 handles one request at a time; never overlap requests.
        self._lock = asyncio.Lock()

    async def _request(self, method: str, path: str, data: dict[str, str] | None = None) -> LampState:
        headers = {"Connection": "close"}
        if self._api_key:
            headers["X-API-Key"] = self._api_key
        try:
            async with self._session.request(
                method,
                self._base + path,
                data=data,
                headers=headers,
                timeout=TIMEOUT,
                ssl=False,
                allow_redirects=True,  # POST answers 303 -> GET /
            ) as resp:
                resp.raise_for_status()
                html = await resp.text()
        except (aiohttp.ClientError, TimeoutError) as err:
            raise LampError(f"Error talking to {self._base}: {err}") from err
        state = parse_page(html)
        if state.csrf:
            self._csrf = state.csrf
        return state

    async def get_state(self) -> LampState:
        """Fetch and parse the current state."""
        async with self._lock:
            return await self._request("GET", "/")

    async def _post(self, path: str, value: str | None = None) -> LampState:
        if self._csrf is None and not self._api_key:
            await self._request("GET", "/")
        # The firmware reads formdata['csrf'] unconditionally, so always send it.
        data = {"csrf": self._csrf or ""}
        if value is not None:
            data["value"] = value
        return await self._request("POST", path, data)

    async def post(self, path: str, value: str | None = None) -> LampState:
        """Submit a form; returns the state after the change."""
        async with self._lock:
            return await self._post(path, value)

    async def set_value(self, path: str, value: float | int | str) -> LampState:
        """Set a slider, colour or multiple-choice control."""
        if isinstance(value, float):
            value = f"{value:.4f}".rstrip("0").rstrip(".")
        return await self.post(path, str(value))

    async def turn_on(self) -> LampState:
        """Switch the lamp on."""
        return await self.post(PATH_ON)

    async def turn_off(self) -> LampState:
        """Switch the lamp off."""
        return await self.post(PATH_OFF)

    async def select_animation(self, target: str, known: list[str]) -> LampState:
        """Step through animations with next/previous until target is active."""
        async with self._lock:
            state = await self._request("GET", "/")
            if not state.is_on:
                state = await self._post(PATH_ON)
            for _ in range(2 * max(len(known), 1) + 2):
                if state.animation == target:
                    return state
                path = PATH_NEXT
                if target in known and state.animation in known:
                    n = len(known)
                    delta = (known.index(target) - known.index(state.animation)) % n
                    if delta > n // 2:
                        path = PATH_PREVIOUS
                previous = state.animation
                state = await self._post(path)
                if state.animation == previous:
                    raise LampAuthError("Lamp ignored next/previous")
            raise LampError(f"Animation {target} not found on lamp")

    async def scan(self) -> list[dict[str, Any]]:
        """Cycle once through all animations and record their settings.

        The lamp briefly shows every animation and ends where it started
        (and is switched off again if it was off).
        """
        async with self._lock:
            state = await self._request("GET", "/")
            was_off = not state.is_on
            if was_off:
                state = await self._post(PATH_ON)
                if not state.is_on:
                    raise LampAuthError("Lamp ignored 'on' command")
            animations: list[dict[str, Any]] = []
            start = state.animation
            try:
                for _ in range(MAX_ANIMATIONS):
                    prefix = f"/ani/{state.animation}/"
                    animations.append(
                        {
                            "key": state.animation,
                            "caption": state.animation_caption,
                            "controls": [
                                c.as_dict()
                                for p, c in state.controls.items()
                                if p.startswith(prefix)
                            ],
                        }
                    )
                    state = await self._post(PATH_NEXT)
                    if state.animation == start:
                        break
            finally:
                if was_off:
                    await self._post(PATH_OFF)
            if len(animations) < 2:
                # Either the key is wrong (next was ignored) or there is
                # only one animation; Great Circles ships with 12.
                raise LampAuthError("Lamp ignored 'next' command")
            return animations
