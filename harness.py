"""The smallest agent harness: five functional primitives around one model call."""
# 1. DECISION MAKING: decide how to act. One request to the model, one response back.
import json, os, urllib.error, urllib.request

HOST = os.environ.get("HARNESS_HOST", "http://localhost:11434")   # Ollama, running on this computer
MODEL = os.environ.get("HARNESS_MODEL", "qwen3.5:9b")
CONTEXT = int(os.environ.get("HARNESS_CONTEXT", 16384))           # how many tokens the model may take in at once

class ContextFull(Exception):
    """The server said the request does not fit in the model's context."""

def decide(context):
    """Send the context to the model and return its reply: words, or commands it wants run."""
    body = {"model": MODEL, "stream": False,
            "think": False,                     # answer directly. True shows the model's reasoning but is much slower
            "truncate": False,                  # if the request is too long, say so. Don't quietly drop the start of it
            "options": {"num_ctx": CONTEXT,     # how much it may take in
                        "temperature": 0},      # the same context gives the same decision, so runs repeat
            **context}
    request = urllib.request.Request(HOST + "/api/chat", json.dumps(body).encode(), {"content-type": "application/json"})
    try:
        with urllib.request.urlopen(request) as response:
            reply = json.load(response)
    except urllib.error.HTTPError as error:
        text = error.read().decode()
        raise (ContextFull if "context" in text else RuntimeError)(text)
    if reply.get("done_reason") == "length":    # the reply itself ran out of room
        raise ContextFull("the reply was cut off because the context filled up")
    return reply["message"]

# 2. INPUT HANDLING: take inputs in. Here, a line the user types.
def take_input():
    """The next thing the user says, or None when there is no more."""
    try:
        return input("> ")
    except EOFError:
        return None

# 3. OUTPUT HANDLING: carry the action into the environment. Print the model's words, run its commands.
import subprocess

SHELL = {"type": "function", "function": {
    "name": "shell", "description": "Run a command in the system shell and return what it prints.",
    "parameters": {"type": "object", "required": ["command"], "properties": {"command": {"type": "string"}}}}}

def handle_output(message):
    """Act on what the model decided. Returns the results of any commands it ran."""
    if message.get("content"):
        print("<", message["content"])
    results = []
    for call in message.get("tool_calls", []):
        command = call["function"]["arguments"]["command"]
        print("$", command)
        done = subprocess.run(command, shell=True, capture_output=True, text=True)   # the system's default shell
        output = (done.stdout + done.stderr)[:4000] or "(no output)"   # capped, so one command can't flood the context
        print(output, end="" if output.endswith("\n") else "\n")
        results.append({"role": "tool", "tool_name": "shell", "content": output})
    return results

# 4. CONTROL FLOW: loop back. Input > context > decision > output, until the model gives a final answer.
def run():
    """Talk with the agent until the user types exit."""
    messages = []
    while (text := take_input()) not in (None, "exit"):
        messages.append({"role": "user", "content": text})
        while True:
            try:
                message = decide(assemble(messages))
            except ContextFull:                # the conversation outgrew the model: summarize it and try again
                messages = compact(messages)
                continue
            messages.append(message)
            results = handle_output(message)
            if not results:                    # no command asked for: this is the final answer
                break
            messages += results                # what its actions returned comes back in as input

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
- To recall something, read or search the file. When the user asks about themselves or about earlier work, check the file first, before you answer."""
    return {"messages": [{"role": "system", "content": system}] + messages, "tools": [SHELL]}

def compact(messages):
    """The context is full: replace everything before the newest step with the model's own summary of it."""
    newest = max(i for i, m in enumerate(messages) if m["role"] != "tool")   # the user's message, or a command and its results
    older = messages[:newest]
    if len(older) < 2:
        raise ContextFull("the newest step alone is larger than the model's context")
    for start in [i for i, m in enumerate(older) if m["role"] == "user"]:    # if even the summary request is too long, leave out the oldest turns
        request = assemble(older[start:] + [{"role": "user", "content": SUMMARIZE}])
        try:
            summary = decide({"messages": request["messages"]})["content"]
        except ContextFull:
            continue
        print("! the context was full, so the earlier conversation was replaced by this summary:\n" + summary)
        return [{"role": "user", "content": "[Your working memory filled up. This is your own summary of it.]\n" + summary}] + messages[newest:]
    raise ContextFull("the conversation could not be summarized within the model's context")

if __name__ == "__main__":
    run()
