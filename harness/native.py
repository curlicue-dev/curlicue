"""For models that were trained to call tools (the <function=...> format). They get the commands as functions and call them in their own words.

The rest of the agent only knows its own tags. Everything is translated on the way to the model and back, so conversations are stored in one format.
The texts here are word for word those of the models' chat template.
"""
import json
import re

from harness.commands import CommandError, HELP, parse

WHAT = {"path": "The file, for example game.js", "content": "The whole file, exactly as it must be saved", "find": "Text copied exactly from the file. It must appear only once in the file",
        "replace": "The new text that takes its place", "text": "The text", "files": "Only look in these files, for example *.js", "lines": "Only these lines, for example 40-90", "to": "The new name",
        "file": "The script", "args": "Its arguments", "keys": "Keys to press, for example Enter,Right,Down", "size": "For example 512x512", "address": "The address of the page"}
# name: (what must be given, what may be given, the part that stands between our tags)
SHAPES = {"list": ([], ["path"], ""), "search": (["text"], ["files"], ""), "read": (["path"], ["lines"], ""), "write": (["path", "content"], [], "content"),
          "edit": (["path", "find", "replace"], [], ""), "move": (["path", "to"], [], ""), "delete": (["path"], [], ""), "run": (["file"], ["args"], ""), "test": ([], [], ""),
          "open_page": (["path"], ["keys"], ""), "make_image": (["path", "text"], ["size"], "text"), "view_image": (["path"], [], ""), "web_search": (["text"], [], ""),
          "web_read": (["address"], [], ""), "done": (["text"], [], "text"), "ask": (["text"], [], "text"), "problem": (["text"], [], "text")}
BEFORE = "# Tools\n\nYou have access to the following functions:\n\n<tools>"
AFTER = """
</tools>

If you choose to call a function ONLY reply in the following format with NO suffix:

<tool_call>
<function=example_function_name>
<parameter=example_parameter_1>
value_1
</parameter>
<parameter=example_parameter_2>
This is the value for the second parameter
that can span
multiple lines
</parameter>
</function>
</tool_call>

<IMPORTANT>
Reminder:
- Function calls MUST follow the specified format: an inner <function=...></function> block must be nested within <tool_call></tool_call> XML tags
- Required parameters MUST be specified
- You may provide optional reasoning for your function call in natural language BEFORE the function call, but NOT after
- If there is no function call available, answer the question like normal with your current knowledge and do not tell the user about function calls
</IMPORTANT>

"""
HELPS = {name: re.compile(re.escape(text).replace(re.escape("{seconds}"), r"\d+") + r"\s*") for name, text in HELP.items()}


def tool(name, help_text):
    needed, extra, _ = SHAPES[name]
    about = help_text.strip().rsplit(">\n", 1)[-1].strip()       # what stands after the example
    fields = {key: {"type": "string", "description": WHAT[key]} for key in needed + extra}
    return {"type": "function", "function": {"name": name, "description": about, "parameters": {"type": "object", "properties": fields, "required": needed}}}


def call(name, values):
    inside = "".join(f"<parameter={key}>\n{value}\n</parameter>\n" for key, value in values.items() if value not in (None, ""))
    return f"<tool_call>\n<function={name}>\n{inside}</function>\n</tool_call>"


def _said(text):
    """One of our own commands in a stored reply, as a function call."""
    try:
        command = parse(text, complete=True)
    except CommandError:
        return text
    if not command:
        return text
    needed, extra, body = SHAPES[command.name]
    values = {key: command.body if key == body else command.values.get(key) for key in needed + extra}
    return f"{text[:command.start].strip()}\n\n{call(command.name, values)}".strip()


def outgoing(messages):
    """The conversation as the model knows it. Unchanged if it has no commands to give."""
    system = messages[0]["content"] if messages and messages[0]["role"] == "system" else ""
    if not isinstance(system, str):
        return messages
    found = {name: match for name, pattern in HELPS.items() if (match := pattern.search(system))}
    if not found:
        return messages
    first = min(match.start() for match in found.values())
    tools = [tool(name, match[0]) for name, match in sorted(found.items(), key=lambda item: item[1].start())]
    rest = system[:first] + "\0" + system[first:]
    for name in found:
        rest = HELPS[name].sub("", rest, 1)
    rest = rest.replace("\0", "They are the functions listed at the top.\n\n")
    result = [{"role": "system", "content": BEFORE + "".join("\n" + json.dumps(t, ensure_ascii=False) for t in tools) + AFTER + rest.strip()}]
    for number, message in enumerate(messages[1:], 1):
        content = message["content"]
        if isinstance(content, str) and message["role"] == "assistant":
            content = _said(content)
        elif isinstance(content, str):
            for name, pattern in HELPS.items():                  # an error message that shows how a command is written
                content = pattern.sub(lambda _, name=name: call(name, {key: "..." for key in SHAPES[name][0]}), content)
            content = content.replace('It must start on its own line, with values in double quotes. Example: <read path="game.js"/>', "Write it like this:\n" + call("read", {"path": "game.js"}))
            if number > 1:
                content = f"<tool_response>\n{content}\n</tool_response>"
        result.append({**message, "content": content})
    return result


def grammar(rule):
    """A forced beginning such as "<edit ", for the other format."""
    names = [name for name in SHAPES if re.search(rf"[\"<]{name}[\" >/]", rule)]
    return 'root ::= "<tool_call>\\n<function=" (' + " | ".join(f'"{name}"' for name in names) + r') ">" [^\x00]*'
