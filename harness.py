"""An agent harness: the body around a model."""
# 1. DECISION MAKING: the model decides. One request to it, one response back, streamed or whole.
import functools, json, os, urllib.error, urllib.parse, urllib.request

HOST = os.environ.get("HARNESS_HOST")
MODEL = os.environ.get("HARNESS_MODEL")
KEY = os.environ.get("HARNESS_KEY")

class ContextFull(Exception):
    """The server refused the request: it is larger than the model's context."""

def send(path, data=None):
    headers = {"content-type": "application/json", "x-api-key": KEY or "", "anthropic-version": "2023-06-01"}
    try:
        return urllib.request.urlopen(urllib.request.Request(urllib.parse.urljoin(HOST + "/", path), data and json.dumps(data).encode(), headers))
    except urllib.error.HTTPError as error:
        text = error.read().decode()
        raise (ContextFull if error.code == 400 and "context" in text else RuntimeError)(text)

@functools.lru_cache
def card():
    """What the server lists for the model: its context window and how much it may put out."""
    return next(listed for listed in json.load(send("../models"))["data"] if listed["id"] == MODEL)

def body(messages, tools=(), system="", **more):
    return {"model": MODEL, "max_tokens": card()["max_output_tokens"], "system": system, "messages": messages, "tools": list(tools), **more}

def request(messages, tools=(), stream=True, system=""):
    """Send the messages. Returns the response as the server's payloads: one event each as it streams, or one message in all."""
    response = send("v1/messages", body(messages, tools, system, stream=stream))
    def pieces():
        with response:
            if not stream:
                yield json.load(response)
            for line in response:
                if line.startswith(b"data:"):
                    yield json.loads(line[5:])
    return pieces()

def grow(response, piece):
    """The response so far with one more piece added: the message the stream's events spell out."""
    kind = piece["type"]
    if kind in ("message", "message_start"):
        message = piece.get("message", piece)
        return {**message, "content": list(message["content"])}
    if kind == "content_block_start":
        response["content"].append(dict(piece["content_block"]))
    if kind == "content_block_delta":                # text, thinking, signature, or a tool call's input as partial JSON
        block = response["content"][piece["index"]]
        for key, value in piece["delta"].items():
            if key != "type":
                block[key] = block.get(key, "") + value
    if kind == "content_block_stop" and "partial_json" in response["content"][piece["index"]]:
        block = response["content"][piece["index"]]
        block["input"] = json.loads(block.pop("partial_json") or "{}")
    if kind == "message_delta":
        response.update(piece["delta"], usage={**response.get("usage", {}), **piece.get("usage", {})})
    return response

def weigh(messages, tools=(), system=""):
    """Tokens these messages take, counted by the server."""
    return json.load(send("v1/messages/count_tokens", body(messages, tools, system)))["input_tokens"]

def limit():
    """Tokens the model can take in, as the server lists it: its context window less what it may put out."""
    return card()["context_window"] - card()["max_output_tokens"]
# 2. INPUT HANDLING: what comes in from outside, at any moment. Every input is a request payload.
import queue, sys, threading

def said(text):
    """A typed line as the request payload it stands for."""
    return {"messages": [{"role": "user", "content": text}], "stream": True}

def words(payload):
    return payload["messages"][-1]["content"]

def listen():
    """Read lines from standard input into an inbox, for as long as there is input. Piped lines are request payloads; typed lines become one."""
    inbox = queue.Queue()
    def read():
        typed = sys.stdin.isatty()
        for line in sys.stdin:
            inbox.put(said(line.rstrip("\n")) if typed else json.loads(line))
    inbox.listener = threading.Thread(target=read, daemon=True)
    inbox.listener.start()
    return inbox

def take(inbox):
    """The next input, waiting for it. None when input has ended."""
    while inbox.empty() and inbox.listener.is_alive():
        inbox.listener.join(0.1)
    return None if inbox.empty() else inbox.get()
# 3. OUTPUT HANDLING: what goes out. Payloads as they are, or marks at a terminal, and the shell the model acts through.
import atexit, signal, subprocess, tempfile, threading, time

MARKS = {"session": "session ", "input": "\n> ", "thinking": "~ ", "reply": "< ", "command": "$ ",
         "ask": "? ", "result": "|_ = ", "notice": "! "}
TYPED = ("input", "ask")
SHELL = {"name": "shell", "description": "Run a command in the shell.", "input_schema": {
    "type": "object", "required": ["command", "timeout"], "properties": {
        "command": {"type": "string"},
        "timeout": {"type": "number", "description": "Seconds the command may take before it is stopped."}}}}
DENIAL = "[Denial]"                                   # the result of a command the user refused
JSON = True                                          # payloads out as they are; False at a terminal, where marks are shown
shown, started = None, []

def emit(payload):
    """When not interactive a payload goes out as it is: each piece from the server, each message the harness adds."""
    JSON and print(json.dumps(payload), flush=True)
    return payload

def show(kind, text="", mark=True):
    """Put one piece of output in front of the user as a marked line. Interactive use only."""
    global shown
    if JSON:
        return
    if kind != shown and mark:                       # a new line, unless the user just typed one; a blank line after their input
        gap = "" if shown is None else "\n" * ((shown not in TYPED) + (shown == "input"))
        print(gap + MARKS[kind], end="")
    shown = kind
    print(text.replace("\n", "\n   = ") if kind == "result" else text, end="", flush=True)

def receive(stream, inbox):
    """Show a response as it streams and return it as one message. Input arriving stops it; what came is kept."""
    response = {"content": []}
    for piece in stream:
        for key, kind in (("thinking", "thinking"), ("text", "reply")):
            if piece.get("delta", {}).get(key) and inbox.empty():
                show(kind, piece["delta"][key])
        response = grow(response, emit(piece))
        if not inbox.empty():
            break
    stream.close()
    return {"role": "assistant", "content": [{key: value for key, value in block.items() if key != "partial_json"} for block in response["content"]]}

def calls(message):
    return [block for block in message["content"] if block["type"] == "tool_use"]

def stop(pid):
    try:
        os.killpg(pid, signal.SIGKILL)
    except OSError:
        pass

atexit.register(lambda: [stop(pid) for pid in started])

def shell(command, timeout, inbox):
    """Run a command until it ends, its timeout passes, or input arrives. Returns what the shell put out."""
    try:
        with tempfile.TemporaryFile() as output:
            process = subprocess.Popen(command, shell=True, stdin=subprocess.DEVNULL, stdout=output,
                                       stderr=subprocess.STDOUT, start_new_session=True)
            started.append(process.pid)
            end = time.monotonic() + float(timeout or "inf")
            while process.poll() is None and inbox.empty() and time.monotonic() < end:
                time.sleep(0.05)
            if process.poll() is None:
                stop(process.pid)
            output.seek(0)
            return output.read().decode(errors="replace")
    except (OSError, TypeError, ValueError) as error:
        return str(error)

def allowed(call, inbox, auto=False):
    """Ask the user about one tool call, unless auto. True to run it, False when refused, None when input interrupted."""
    if not inbox.empty():
        return None
    if auto:
        return True
    show("command", call["input"].get("command", ""))
    show("ask")
    answer = take(inbox)
    return bool(answer) and words(answer) == "y"

def act(calls, inbox, auto=False):
    """The tool calls of one response: each approved by the user unless auto, then all run at the same time. Returns the message that carries their results, in the order of the calls. The results are input: the loop carries them into the next cycle."""
    verdicts, outputs = [allowed(call, inbox, auto) for call in calls], {}
    def run(call):
        outputs[call["id"]] = shell(call["input"].get("command"), call["input"].get("timeout"), inbox)
    running = [threading.Thread(target=run, args=(call,)) for call, ok in zip(calls, verdicts) if ok]
    for thread in running:
        thread.start()
    for thread in running:
        thread.join()
    results = []
    for call, ok in zip(calls, verdicts):
        if ok and (auto or len(calls) > 1):          # name the command again when its result does not follow its own question
            show("command", call["input"].get("command", ""))
        if ok:
            show("result", outputs[call["id"]].rstrip("\n"))
        results.append({"type": "tool_result", "tool_use_id": call["id"], "content": outputs[call["id"]] if ok else DENIAL if ok is False else ""})
    return [emit({"role": "user", "content": results})] if results else []
# 4. CONTROL FLOW: input > model > output, and repeat.
INTERRUPT = {"role": "system", "content": "[Interrupt]"}

def loop(session, inbox, ask, auto=False, once=False):
    """Run cycles until input ends, or the user says exit and the model has answered it. Yields the messages each cycle added."""
    stream = True
    working = False                                  # True while the model has not handed back to the user
    while True:
        new = []
        if not working or not inbox.empty():         # wait for input, or take the input that interrupted
            show("input", mark=not working)          # the prompt, or just note that the user typed
            payload = take(inbox)
            if payload is None:
                return
            stream = payload.get("stream", True)
            once = once or words(payload) == "exit"  # exit goes to the model like any input; its answer is the last
            new += ([emit(INTERRUPT)] if working else []) + payload["messages"]
        message = receive(ask(session, new, stream), inbox)
        new += [message] * bool(message["content"]) + act(calls(message), inbox, auto)
        working = bool(calls(message)) or not inbox.empty()
        yield new
        if once and not working:
            return
# 5. CONTEXT ASSEMBLY: what the model is told. Who it is, where it is, what it remembers.
import argparse, pathlib, secrets

HOME = pathlib.Path.home() / ".harness"
SYSTEM = """You are an agent. You act through the shell.
The shell tool runs a command and returns what the shell put out. You set its timeout in seconds.
Your past is {past}: one line per episode, {{"idx": 1, "messages": [...]}}. It only grows. Read it with the shell when you need something that is no longer in the conversation.
[ episode 1 | directory | tokens used of tokens available ] is your own sense of yourself, not a message from the user: your time (the episode you are in), your place (the folder you are in), and your bandwidth (how much of your context is used).
[Interrupt] means new input from the user stopped you mid-thought, mid-reply or mid-command. What you had so far is kept. Respond to the input that follows it.
[Denial] as a command's result means the user refused it: stop and hand back to the user.
[Compacted] means the conversation outgrew your context and was replaced by the summary that follows it.
exit from the user means they are leaving: say goodbye and summarize what was done. When they return, say where you left off."""
SUMMARIZE = "Summarize the conversation so far so that you can continue it from the summary alone."

def open_session(name=None):
    """A session is a folder: working.jsonl is what the model has in mind, episodic.jsonl is everything that happened."""
    folder = HOME / (name or secrets.token_hex(2))
    folder.mkdir(parents=True, exist_ok=True)
    lines = lambda file: [json.loads(line) for line in (folder / file).read_text().splitlines()] if (folder / file).exists() else []
    return {"folder": folder, "messages": lines("working.jsonl"), "episodes": len(lines("episodic.jsonl"))}

def remember(session, new):
    """Store a cycle: appended to the past, and working memory written as it now stands."""
    session["messages"] += new
    session["episodes"] += 1
    with open(session["folder"] / "episodic.jsonl", "a") as past:
        past.write(json.dumps({"idx": session["episodes"], "messages": new}) + "\n")
    (session["folder"] / "working.jsonl").write_text("".join(json.dumps(m) + "\n" for m in session["messages"]))

def system(session):
    return SYSTEM.format(past=session["folder"] / "episodic.jsonl")

def meter(session, messages):
    """The model's sense of itself for the request these messages make: weighed with the meter in place, until the number it shows is the number it weighs."""
    line = lambda used: {"role": "system", "content": f"[ episode {session['episodes'] + 1} | {os.getcwd()} | {used} of {limit()} tokens ]"}
    used = session.get("used", 0)
    while (weighed := weigh(messages + [line(used)], [SHELL], system(session))) != used:
        used = weighed
    session["used"] = used
    return line(used)

def summarize(messages):
    """The model's summary of these messages. When they do not fit, or leave it no room to answer, summarize each half."""
    try:
        ask = [{"role": "user", "content": json.dumps(messages)}, {"role": "system", "content": SUMMARIZE}]
        summary = "".join(piece.get("delta", {}).get("text", "") for piece in request(ask))
    except ContextFull:
        summary = ""
    if summary or len(messages) < 2:
        return summary
    half = len(messages) // 2
    return summarize(messages[:half]) + "\n" + summarize(messages[half:])

def compact(session):
    """Replace working memory with the model's own summary of it. The past keeps everything."""
    show("notice", "compacting")
    summary = summarize(session["messages"])
    if not summary.strip():
        raise ContextFull("the input alone is larger than the context")
    session["messages"] = [{"role": "system", "content": "[Compacted]\n" + summary}]

def ask(session, new, stream=True):
    """Assemble the context, weigh it, and send it with the meter. Compact when the server says it is full."""
    while True:
        try:
            messages = session["messages"] + new
            return request(messages + [meter(session, messages)], [SHELL], stream, system(session))
        except ContextFull:
            compact(session)

def main():
    global HOST, MODEL, JSON
    parser = argparse.ArgumentParser(description="An agent harness. At a terminal: type to talk, type while it works to interrupt, exit to quit. "
                                                 "With a prompt or piped input: request payloads in, response payloads out.")
    parser.add_argument("prompt", nargs="?", help="one input: answer it and exit")
    parser.add_argument("-r", "--resume", metavar="ID", help="continue a session, or start one with this id")
    parser.add_argument("-a", "--auto", action="store_true", help="run commands without asking")
    parser.add_argument("-m", "--model", default=MODEL, required=not MODEL, help="model to use (or set HARNESS_MODEL)")
    parser.add_argument("-H", "--host", default=HOST, required=not HOST, help="server to reach (or set HARNESS_HOST)")
    args = parser.parse_args()
    HOST, MODEL, JSON = args.host, args.model, bool(args.prompt) or not sys.stdin.isatty()   # marks only when someone is typing
    session = open_session(args.resume)
    inbox = listen()
    if args.prompt:
        inbox.put(said(args.prompt))
    show("session", session["folder"].name)
    for new in loop(session, inbox, ask, args.auto, bool(args.prompt)):
        remember(session, new)
    JSON or print()

if __name__ == "__main__":
    main()
