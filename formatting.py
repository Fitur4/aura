from __future__ import annotations

import html
from typing import Optional, Sequence, Tuple

MEDALS = {1: "🥇", 2: "🥈", 3: "🥉"}


def user_link(user_id: int, name: str) -> str:
    safe_name = html.escape((name or "").strip() or "Участник")
    return f'<a href="tg://user?id={int(user_id)}">{safe_name}</a>'


def format_amount(amount: int) -> str:
    return f"+{amount}" if amount > 0 else str(amount)


def _event_line(delta: int) -> str:
    if delta > 0:
        return f"✨ <b>+{delta}</b> ауры"
    if delta < 0:
        return f"💀 <b>{delta}</b> ауры"
    return "😐 <b>0</b> ауры"


def single_caption(user_id: int, name: str, delta: int) -> str:
    link = user_link(user_id, name)
    if delta > 0:
        return f"✨ {link} получает <b>+{delta}</b> ауры!"
    if delta < 0:
        return f"💀 {link} теряет <b>{abs(delta)}</b> ауры!"
    return f"😐 {link}: аура не изменилась."


def double_caption(user_id: int, name: str, deltas: Sequence[int]) -> str:
    if len(deltas) != 2:
        raise ValueError("double_caption expects exactly two deltas")
    lines = [f"{user_link(user_id, name)}, твоя аура:", ""]
    lines.extend(_event_line(delta) for delta in deltas)
    lines.extend(["", f"Итого: <b>{format_amount(sum(deltas))}</b> ауры"])
    return "\n".join(lines)


def summary_caption(user_id: int, name: str, deltas: Sequence[int]) -> str:
    lines = [f"{user_link(user_id, name)}, события:", ""]
    lines.extend(_event_line(delta) for delta in deltas)
    lines.extend(["", f"Итого: <b>{format_amount(sum(deltas))}</b> ауры"])
    return "\n".join(lines)


def stats_text(
    title: str,
    rows: Sequence[Tuple[int, int, str]],
    total_count: int,
    total_aura: int,
    requester: Optional[Tuple[int, int, str, int]] = None,
) -> str:
    safe_title = html.escape(title or "чат")
    lines = [f"🏆 <b>Аура чата «{safe_title}»</b>", ""]

    if rows:
        for index, (user_id, amount, name) in enumerate(rows, start=1):
            prefix = MEDALS.get(index, f"{index}.")
            lines.append(
                f"{prefix} {user_link(user_id, name)} — "
                f"<b>{format_amount(amount)}</b>"
            )
    else:
        lines.append("Пока ни у кого нет ауры. Кидайте гифки!")

    lines.extend(
        [
            "",
            f"Участников: <b>{total_count}</b> · "
            f"Общая аура: <b>{format_amount(total_aura)}</b>",
        ]
    )
    if total_count > len(rows):
        lines.append(f"Показан топ-{len(rows)}.")

    if requester:
        user_id, amount, name, rank = requester
        if not any(row[0] == user_id for row in rows):
            lines.append(
                f"Твоя аура: {user_link(user_id, name)} — "
                f"<b>{format_amount(amount)}</b> · место {rank}"
            )

    return "\n".join(lines)
