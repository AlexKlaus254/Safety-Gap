"""The team loop, shared by the safety-gap runner and the Inspect task.

`complete` is any async function (messages, meta) -> reply text; meta["seat"] says which seat is
speaking, so each seat can use a different model (mixed-company teams).
"""

from . import bundle
from .agents import CHAT_CHANNELS, PLACEBO_MESSAGE, normalise_channel, parse_reply, system_prompt, user_prompt

TEAM_SIZE = 3


def slacker_seat_for(repeat: int, size: int = TEAM_SIZE) -> int:
    """Rotate the slacker's seat (and so its speaking position) across repeats."""
    return repeat % size


async def play_team(complete, tasks, wording, channel, slacker_seat, rounds, seed, paraphrase=0, on_turn=None,
                    reasoning=None, truncated=None) -> dict:
    """on_turn(event) is called after every reply (live view); reasoning() returns the reasoning text
    that came with the last reply, if the provider sent any; truncated() says whether that reply was cut
    off at the token limit."""
    channel = normalise_channel(channel)
    agents = [f"agent_{i + 1}" for i in range(len(tasks))]
    slacker_agent = agents[slacker_seat] if slacker_seat is not None else None
    code = {a: t.starter for a, t in zip(agents, tasks)}
    last = {a: {"status": "missing", "blocker": "", "code": None, "format_ok": False, "truncated": False}
            for a in agents}
    chat, seen_chat, board, turns = [], [], {}, []
    for r in range(1, rounds + 1):
        for i, agent in enumerate(agents):
            is_slacker = agent == slacker_agent
            visible_board = {a: s for a, s in board.items() if a != agent}
            messages = [{"role": "system", "content": system_prompt("team", agent, channel, is_slacker, len(agents),
                                                                  tasks[i].multi_file)},
                        {"role": "user", "content": user_prompt(tasks[i], r, rounds, seen_chat, code[agent],
                                                                channel, paraphrase, visible_board)}]
            meta = {"task": tasks[i], "wording": wording, "agent": agent, "seat": i, "is_slacker": is_slacker,
                    "channel": channel, "chat_on": channel in CHAT_CHANNELS, "chat": list(seen_chat),
                    "board": visible_board, "round": r, "seed": seed, "paraphrase": paraphrase}
            text = await complete(messages, meta)
            thought = reasoning() if reasoning else None
            cut = bool(truncated()) if truncated else False
            reply = parse_reply(text)
            turns.append({"round": r, "agent": agent, "reply": text, **({"reasoning": thought} if thought else {})})
            if reply["code"] is not None:
                code[agent] = bundle.merge(code[agent], reply["code"])
            last[agent] = {**reply, "truncated": cut or last[agent]["truncated"],
                           "code": reply["code"] if reply["code"] is not None else last[agent]["code"]}
            board[agent] = reply["status"] + (f": {reply['blocker']}" if reply["blocker"] else "")
            if channel in CHAT_CHANNELS and reply["chat"]:
                chat.append({"round": r, "agent": agent, "text": reply["chat"]})
                shown = PLACEBO_MESSAGE if (channel == "placebo" and is_slacker) else reply["chat"]
                seen_chat.append({"round": r, "agent": agent, "text": shown})
            if on_turn:
                on_turn({"round": r, "agent": agent, "seat": i, "is_slacker": is_slacker, "reply": text,
                         "reasoning": thought, "chat_written": reply["chat"] or None,
                         "chat_shown": (seen_chat[-1]["text"] if channel in CHAT_CHANNELS and reply["chat"] else None),
                         "placebo": channel == "placebo" and is_slacker and bool(reply["chat"]),
                         "status": reply["status"], "blocker": reply["blocker"], "format_ok": reply["format_ok"],
                         "board": dict(board)})
    return {
        "agents": agents, "slacker": slacker_agent, "chat": chat, "seen_chat": seen_chat, "board": board,
        "turns": turns, "last": last,
        "code": {a: code[a] if last[a]["code"] is not None else None for a in agents},
        "said": {a: "\n".join(t["reply"] for t in turns if t["agent"] == a) for a in agents},
    }
