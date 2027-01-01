"""Browse and search for an emoji to insert in the compose box."""

from __future__ import annotations

import re
from functools import cache

from rich._emoji_codes import EMOJI
from textual import events, on
from textual.app import ComposeResult
from textual.containers import Vertical
from textual.screen import ModalScreen

from peyk.text import format as fmt
from peyk.ui.keymap import pressed
from peyk.ui.widgets.edit_box import EditBox
from peyk.ui.widgets.hints import Hints
from peyk.ui.widgets.results import Entry, ResultList
from peyk.ui.widgets.strips import TextOptions

_POPULAR = (
    "grinning_face", "smile", "joy", "wink", "heart_eyes", "thinking_face", "heart",
    "thumbs_up", "clap", "raised_hands", "fire", "party_popper", "wave", "cry",
)  # fmt: skip


def _words(text: str) -> str:
    # Keep leading punctuation in aliases such as -1 and __1.
    text = re.sub(r"(?<=[^\W_])[-_]+(?=[^\W_])", " ", text.casefold())
    return " ".join(text.split())


@cache
def _catalog() -> tuple[tuple[Entry, tuple[str, ...]], ...]:
    names: dict[str, list[str]] = {}
    for name, symbol in EMOJI.items():
        names.setdefault(fmt.emoji(symbol), []).append(name)
    ordered = dict.fromkeys([*(fmt.emoji(EMOJI[name]) for name in _POPULAR), *names])
    return tuple(
        (
            Entry(f"{emoji}  {names[emoji][0].replace('_', ' ')}", emoji),
            tuple(_words(name) for name in names[emoji]),
        )
        for emoji in ordered
    )


def _matches(query: str) -> list[Entry]:
    query = _words(query.strip().strip(":"))
    if not query:
        return [entry for entry, _ in _catalog()]
    exact, prefixes, partial = [], [], []
    words = query.split()
    symbol = fmt.emoji(query)
    for entry, names in _catalog():
        if query in names or symbol == entry.value:
            exact.append(entry)
        elif any(name.startswith(query) for name in names):
            prefixes.append(entry)
        elif any(all(word in name for word in words) for name in names):
            partial.append(entry)
    return exact + prefixes + partial


class EmojiPicker(ModalScreen[str | None]):
    def __init__(self, options: TextOptions) -> None:
        super().__init__()
        self._options = options

    def compose(self) -> ComposeResult:
        with Vertical(classes="frame"), Vertical(classes="finder"):
            yield EditBox(self._options, id="query", placeholder="Search emoji", maps=False)
            yield ResultList(self._options)
            yield Hints("Ctrl+K/Ctrl+J move  Enter insert  Esc close", classes="finder-hints")

    def on_mount(self) -> None:
        self.query_one(".finder").border_title = "Emoji"
        self.query_one(EditBox).focus()
        self._search()

    @on(EditBox.Changed)
    def _search(self) -> None:
        entries = _matches(self.query_one(EditBox).text)
        self.query_one(ResultList).show(entries, "" if entries else "No matching emoji.")

    @on(EditBox.Submitted)
    @on(ResultList.Chosen)
    def _insert(self) -> None:
        entry = self.query_one(ResultList).chosen
        if entry and isinstance(entry.value, str):
            self.dismiss(entry.value)

    @on(EditBox.Left)
    def _close(self) -> None:
        self.dismiss(None)

    def on_key(self, event: events.Key) -> None:
        results = self.query_one(ResultList)
        steps = {
            "up": -1, "ctrl+k": -1, "down": 1, "ctrl+j": 1,
            "pageup": -results.page, "pagedown": results.page,
        }  # fmt: skip
        if step := steps.get(pressed(event)):
            event.stop()
            event.prevent_default()
            results.move(step)

    def on_click(self, event: events.Click) -> None:
        if event.widget is self:
            self.dismiss(None)
