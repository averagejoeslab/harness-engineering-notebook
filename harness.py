"""The smallest agent harness: five functional primitives around one model call."""
# 1. DECISION MAKING: decide how to act. One request to the model, one response back.
import json, os, urllib.error, urllib.request

HOST = os.environ.get("HARNESS_HOST", "http://localhost:11434")   # Ollama, running on this computer
MODEL = os.environ.get("HARNESS_MODEL", "qwen3.5:4b")
CONTEXT = int(os.environ.get("HARNESS_CONTEXT", 16384))           # how many tokens the model may take in at once

class ContextFull(Exception):
    """The server said the request does not fit in the model's context."""

def decide(context):
    """Send the context to the model and return its reply: its thinking, its words, and commands it wants run."""
    body = {"model": MODEL, "stream": False,
            "think": True,                      # reason before answering. False is faster but less careful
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

# 3. OUTPUT HANDLING: carry the action into the environment. Print the model's thinking and words, run its commands.
import subprocess

SHELL = {"type": "function", "function": {
    "name": "shell", "description": "Run a command in the system shell and return what it prints.",
    "parameters": {"type": "object", "required": ["command"], "properties": {"command": {"type": "string"}}}}}

def handle_output(message):
    """Act on what the model decided. Returns what each command it ran printed."""
    if message.get("thinking"):
        print("~", message["thinking"])
    if message.get("content"):
        print("<", message["content"])
    results = []
    for call in message.get("tool_calls", []):
        command = call["function"]["arguments"]["command"]
        print("$", command)
        done = subprocess.run(command, shell=True, capture_output=True, text=True)   # the system's default shell
        output = (done.stdout + done.stderr)[:4000] or "(no output)"   # capped, so one command can't flood the context
        print("|_", output.rstrip("\n").replace("\n", "\n   "))
        results.append(output)
    return results

# 4. CONTROL FLOW: loop back. Input > context > decision > output, until the model gives a final answer.
def run():
    """Talk with the agent until the user types exit, or the context is full."""
    events = []                                # everything that has happened so far, in order
    while (text := take_input()) not in (None, "exit"):
        events.append(("input", text))
        while True:
            try:
                message = decide(assemble(events))
            except ContextFull:                # the conversation outgrew the model: stop here instead of crashing
                print("[The context is full, so this conversation ends here. Run the agent again to start a new one.]")
                return
            events.append(("decision", message))
            results = handle_output(message)
            if not results:                    # no command asked for: this is the final answer
                break
            events += [("result", result) for result in results]   # what its actions returned comes back in as input

# 5. CONTEXT ASSEMBLY: set what came in beside the goal. Each thing that happened goes in the role the model was trained on.
import datetime, platform

def assemble(events):
    """Everything the model is handed to decide on."""
    system = (f"You are an agent. Talk to the user by replying in plain words. To act or to look something up, use the "
              f"shell tool, which runs commands in the default shell on {platform.system()}. Today is {datetime.date.today()}.")
    messages = [{"role": "system", "content": system}]                 # system: who the agent is and where it is
    for kind, value in events:
        if kind == "input":                                            # user: what the person typed
            messages.append({"role": "user", "content": value})
        if kind == "decision":                                         # assistant: what the model itself decided
            messages.append({"role": "assistant", "content": value["content"], "tool_calls": value.get("tool_calls", [])})
        if kind == "result":                                           # tool: what a command it asked for returned
            messages.append({"role": "tool", "tool_name": "shell", "content": value})
    return {"messages": messages, "tools": [SHELL]}

if __name__ == "__main__":
    run()
