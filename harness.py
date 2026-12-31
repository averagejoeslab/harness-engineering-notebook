"""The smallest agent harness: five functional primitives around one model call."""
# 1. DECISION MAKING: decide how to act. One request to the model, one response back.
import json, os, urllib.request

HOST = os.environ.get("HARNESS_HOST", "http://localhost:11434")   # Ollama, running on this computer
MODEL = os.environ.get("HARNESS_MODEL", "qwen3.5:9b")
KEY = os.environ.get("HARNESS_KEY", "ollama")                     # Ollama needs no key; other servers do

def decide(context):
    """Send the context to the model and return what it decided: text, tool calls, or both."""
    body = {"model": MODEL, "max_tokens": 4096, **context}
    headers = {"content-type": "application/json", "x-api-key": KEY, "anthropic-version": "2023-06-01"}
    request = urllib.request.Request(HOST.rstrip("/") + "/v1/messages", json.dumps(body).encode(), headers)
    with urllib.request.urlopen(request) as response:
        return json.load(response)["content"]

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
            content = decide(assemble(messages))
            messages.append({"role": "assistant", "content": content})
            results = handle_output(content)
            if not results:                # no command asked for: this is the final answer
                break
            messages.append({"role": "user", "content": results})   # what its action returned comes back in as input

# 5. CONTEXT ASSEMBLY: set what came in beside the goal. Where the agent is, what it remembers, the conversation.
import pathlib, platform

HOME = pathlib.Path.home() / ".harness"      # the agent's own folder, the same wherever it is run from
MEMORY = HOME / "MEMORY.md"

def assemble(messages):
    """Everything the model is handed to decide on."""
    HOME.mkdir(exist_ok=True)
    memory = MEMORY.read_text() if MEMORY.exists() else "(nothing yet)"
    system = (f"You are an agent. You act through the shell tool, which runs commands in the default shell on {platform.system()}. "
              f"Your memory is the file {MEMORY}. Append to it with the shell to remember things across runs. "
              f"Right now it holds:\n{memory}")
    return {"system": system, "messages": messages, "tools": [SHELL]}

if __name__ == "__main__":
    run()
