"""The smallest agent harness: five functional primitives around one model call."""
# 1. DECISION MAKING: decide how to act. One request to the model, one response back.
import json, os, urllib.error, urllib.request

HOST = os.environ.get("HARNESS_HOST", "http://localhost:11434")   # Ollama, running on this computer
MODEL = os.environ.get("HARNESS_MODEL", "harness-qwen")           # made from qwen3.5:9b by the Modelfile
KEY = os.environ.get("HARNESS_KEY", "ollama")                     # Ollama needs no key; other servers do
CONTEXT = int(os.environ.get("HARNESS_CONTEXT", 16384))           # tokens the model can take in; matches the Modelfile
used = 0                                                          # tokens the last request took, as the server counted them

class ContextFull(Exception):
    """The server signalled that the request does not fit in the model's context."""

def decide(context):
    """Send the context to the model and return what it decided: thinking, text, tool calls."""
    global used
    body = {"model": MODEL, "max_tokens": 4096, **context}
    headers = {"content-type": "application/json", "x-api-key": KEY, "anthropic-version": "2023-06-01"}
    request = urllib.request.Request(HOST.rstrip("/") + "/v1/messages", json.dumps(body).encode(), headers)
    try:
        with urllib.request.urlopen(request) as response:
            reply = json.load(response)
    except urllib.error.HTTPError as error:                       # some servers refuse a request that is too long
        text = error.read().decode()
        raise (ContextFull if "context length" in text or "too long" in text else RuntimeError)(text)
    usage = reply["usage"]
    used = usage["input_tokens"] + usage.get("cache_read_input_tokens", 0) + usage["output_tokens"]
    cut_short = reply.get("stop_reason") == "max_tokens" and usage["output_tokens"] < body["max_tokens"]
    if cut_short or reply.get("stop_reason") == "model_context_window_exceeded":   # others cut the reply off instead
        raise ContextFull("the reply was cut off because the context filled up")
    return reply["content"]

# 2. INPUT HANDLING: take inputs in. Here, a line the user types.
def take_input():
    """The next thing the user says, or None when there is no more."""
    try:
        return input("> ")
    except EOFError:
        return None

# 3. OUTPUT HANDLING: carry the action into the environment. Print the model's words, run its commands.
import subprocess

SHELL = {"name": "shell", "description": "Run a command in the system shell and return what it prints.",
         "input_schema": {"type": "object", "required": ["command"], "properties": {"command": {"type": "string"}}}}

def handle_output(content):
    """Act on what the model decided. Returns the results of any commands it ran."""
    results = []
    for block in content:
        if block["type"] == "thinking":
            print("~", block["thinking"])
        if block["type"] == "text":
            print("<", block["text"])
        if block["type"] == "tool_use":
            command = block["input"]["command"]
            print("$", command)
            done = subprocess.run(command, shell=True, capture_output=True, text=True)   # the system's default shell
            output = (done.stdout + done.stderr)[:4000]     # capped, so one command can't flood the model's context
            print(output, end="")
            results.append({"type": "tool_result", "tool_use_id": block["id"], "content": output})
    return results

# 4. CONTROL FLOW: loop back. Input > context > decision > output, until the model gives a final answer.
def run():
    """Talk with the agent until the user types exit."""
    messages = []
    while (text := take_input()) not in (None, "exit"):
        messages.append({"role": "user", "content": text})
        while True:
            try:
                content = decide(assemble(messages))
            except ContextFull:                # the conversation outgrew the model: summarize it and carry on
                messages = compact(messages)
                continue
            messages.append({"role": "assistant", "content": content})
            results = handle_output(content)
            if results:
                messages.append({"role": "user", "content": results})   # what its action returned comes back in as input
            if used > CONTEXT / 2:             # half full: summarize now, while everything still fits
                messages = compact(messages)
            if not results:                    # no command asked for: this was the final answer
                break

# 5. CONTEXT ASSEMBLY: set what came in beside the goal. Where the agent is, how its memory works, the conversation.
import datetime, pathlib, platform

HOME = pathlib.Path.home() / ".harness"      # the agent's own folder, the same wherever it is run from
MEMORY = HOME / "MEMORY.md"
SUMMARIZE = ("Your working memory is full. Summarize this whole conversation, from its first message, so you can carry on "
             "from the summary alone. Keep every fact and instruction the user gave you, what you did, and what is left to do.")

def assemble(messages):
    """Everything the model is handed to decide on."""
    HOME.mkdir(exist_ok=True)
    MEMORY.touch()
    today = datetime.date.today()
    system = f"""You are an agent. Talk to the user by replying in plain words. To act or to look something up, use the shell tool, which runs commands in the default shell on {platform.system()}. Today is {today}.

Your working memory is this conversation. When it fills up, it is replaced by your own summary of it.

Your long-term memory is the file {MEMORY}. It outlasts this conversation. You manage it yourself, with the shell.
- To remember something, append one line to the file: "- {today} what you learned", worded the way you would search for it later. Only append. Never overwrite the file.
- To recall something, read or search the file. Do this before you say you don't know something about the user or earlier work."""
    return {"system": system, "messages": messages, "tools": [SHELL]}

def compact(messages):
    """The context is full: replace the conversation with the model's own summary of it."""
    turns = [i for i, m in enumerate(messages) if m["role"] == "user" and isinstance(m["content"], str)]   # safe places to cut
    for start in turns:                        # leave out the oldest turns until what is left fits
        request = assemble(messages[start:] + [{"role": "user", "content": SUMMARIZE}])
        del request["tools"]                   # a summary is words only
        try:
            content = decide(request)
        except ContextFull:
            continue
        summary = "".join(block["text"] for block in content if block["type"] == "text").strip()
        if summary:
            print("! working memory was full, so it was replaced by this summary:\n" + summary)
            return [{"role": "user", "content": "[Your working memory filled up. This is your own summary of it. Carry on from here.]\n" + summary}]
    if len(turns) > 1:                         # no summary would fit: forget the oldest turn instead
        return messages[turns[1]:]
    raise ContextFull("one turn alone is larger than the model's context")

if __name__ == "__main__":
    run()
