"""Общий «статус» Джарвиса: что он сейчас делает.
Инструменты сообщают сюда («Анализирую экран…»), а окно HUD показывает это на экране.
Без HUD set_status просто ничего не делает."""

_listeners = []


def subscribe(fn):
    """Подписаться на изменения статуса: fn(text, kind)."""
    _listeners.append(fn)


def set_status(text, kind="work"):
    """kind: idle / listen / think / speak / work."""
    for fn in list(_listeners):
        try:
            fn(text, kind)
        except Exception:
            pass


def log(text):
    """Строка в журнал действий HUD."""
    set_status(text, "log")
