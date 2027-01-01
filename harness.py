"""The smallest agent harness: five functional primitives around one model call."""
# 1. DECISION MAKING: decide how to act. One request to the model, and its reply comes back piece by piece.
import json, urllib.error, urllib.request

HOST = "http://localhost:11434"                 # Ollama, running on this computer
MODEL = "qwen3.5:4b-q4_K_M"

def decide(context):
    """Send the context to the model. Its reply comes back in pieces: its thinking, its words, and commands it wants run."""
    body = {"model": MODEL,
            "stream": True,                     # send the reply as it is produced, not all at the end
            "think": True,                      # reason before answering
            "truncate": False,                  # if the conversation is too long, refuse it. Don't quietly drop the start
            "options": {"num_ctx": 16384,       # how many tokens the model may take in at once
                        "temperature": 0},      # the same context gives the same decision, so runs repeat
            **context}
    request = urllib.request.Request(HOST + "/api/chat", json.dumps(body).encode(), {"content-type": "application/json"})
    try:
        with urllib.request.urlopen(request) as response:
            for line in response:               # each line is one piece of the reply
                yield json.loads(line)["message"]
    except urllib.error.HTTPError as error:     # the server refused the request
        raise RuntimeError(error.read().decode())   # pass on what it said, as it said it

# 2. INPUT HANDLING: take inputs in. Here, a line the user types.
def take_input():
    """The next thing the user says, or None when there is no more."""
    try:
        return input("> ")
    except EOFError:
        return None

# 3. CONTEXT ASSEMBLY: set what came in before the model. Each thing that happened goes in the role the model expects.
import datetime, platform

TOOLS = []                                      # what the agent can do. Nothing yet

def assemble(events):
    """Everything the model is handed to decide on."""
    system = (f"You are an agent running on a computer with the {platform.system()} operating system. Today is {datetime.date.today()}. "
              f"Talk to the user in plain words. To act on the computer or to look something up, use a tool.")
    messages = [{"role": "system", "content": system}]                 # system: who the agent is and where it is
    for kind, value in events:
        if kind == "input":                                            # user: what the person typed
            messages.append({"role": "user", "content": value})
        if kind == "decision":                                         # assistant: what the model itself decided
            messages.append({"role": "assistant", "content": value["content"], "tool_calls": value.get("tool_calls", [])})
        if kind == "result":                                           # tool: what a command it asked for returned
            messages.append({"role": "tool", "tool_name": "shell", "content": value})
    return {"messages": messages, "tools": TOOLS}

# 4. OUTPUT HANDLING: carry the action out. Print the model's thinking and words as they arrive, then run its commands.
import subprocess

TOOLS.append({"type": "function", "function": {   # the agent's one way to act on its environment: the shell
    "name": "shell", "description": "Run a command in this computer's default shell and return what it prints.",
    "parameters": {"type": "object", "required": ["command"], "properties": {"command": {"type": "string"}}}}})

def handle_output(reply):
    """Act on the model's reply as it arrives. Returns the whole reply, and what each command it ran printed."""
    message, showing = {"content": "", "tool_calls": []}, None
    for piece in reply:
        for part, mark in (("thinking", "~"), ("content", "<")):
            if piece.get(part):
                if showing != part:            # each part starts on its own line, behind its mark
                    print(("\n" if showing else "") + mark, end=" ")
                    showing = part
                print(piece[part].replace("\n", "\n  "), end="", flush=True)
        message["content"] += piece.get("content", "")
        message["tool_calls"] += piece.get("tool_calls", [])
    if showing:
        print()
    results = []
    for call in message["tool_calls"]:
        command = call["function"]["arguments"]["command"]
        print("$", command)
        done = subprocess.run(command, shell=True, capture_output=True, text=True)   # the system's default shell
        output = (done.stdout + done.stderr)[:4000] or "(no output)"   # capped, so one command can't flood the context
        print("|_", output.rstrip("\n").replace("\n", "\n   "))
        results.append(output)
    return message, results

# 5. CONTROL FLOW: loop back. Input > context > decision > output, until the model gives a final answer.
def run():
    """Talk with the agent until the user types exit."""
    events = []                                # everything that has happened so far, in order
    while (text := take_input()) not in (None, "exit"):
        print()                                # a blank line between what you said and what the agent does
        events.append(("input", text))
        while True:
            try:
                message, results = handle_output(decide(assemble(events)))
            except RuntimeError as refusal:    # most often, the conversation has grown longer than the model can take in
                print(refusal)                 # show what the server said, and end the conversation
                return
            events.append(("decision", message))
            if not results:                    # no command asked for: this is the final answer
                break
            events += [("result", result) for result in results]   # what its actions returned comes back in as input
        print()                                # and another before your next turn

if __name__ == "__main__":
    run()
