# Harness Engineering Notebook

Harness engineering is building the harness around a model so that the two together make an agent.

An agent is a system that exists and interacts within an environment, sensing and taking actions in pursuit of a goal. If that definition is right, an agent must do five things: accept inputs, assemble them into context, decide how to act, carry its actions into the environment, and loop back to do it again. These are the five functional primitives of agency. In a language agent, the model is the decision making part and the harness is the other four.

This notebook builds the smallest agent that has all five. It starts with a single call to a model and adds one primitive at a time:

1. **Decision making**: one request to a model running on your own computer, one response back.
2. **Input handling**: a line the user types.
3. **Output handling**: print the model's thinking and words, and run its commands in the system's default shell.
4. **Control flow**: loop until the model gives a final answer, and stop cleanly if its context fills up.
5. **Context assembly**: set everything that has happened into the roles the model was trained on: system, user, assistant, and tool.

The essay behind this is [Functional Primitives of Agency](https://chasedovey.github.io/writing/functional-primitives-of-agency/).

## Before you run it

This agent runs shell commands on your computer. Whatever the model asks for is run, with your permissions, with no check in between. Run it in a folder you can throw away, or in a container or virtual machine.

Real harnesses add sandboxing, tool permissions, and hooks that act as guardrails. This one leaves them out on purpose, to show the smallest version first. The notebook's last section says where each of those belongs.

## What is here

| File | What it is |
|---|---|
| `harness-engineering.ipynb` | The notebook. It opens with a short flipbook on what an agent is, then five code cells write `harness.py`. |
| `assets/harness-flipbook.html` | The flipbook, and the diagram shown before each primitive. |
| `harness.py` | The harness the notebook writes: about 80 lines of code, standard library only. |

## What you need

- Python 3 with JupyterLab.
- About 3.3 GB of disk for the model and about 5 GB of free memory to run it.

The model runs on your own computer through [Ollama](https://ollama.com), so no account or key is needed.

1. Install Ollama from [ollama.com/download](https://ollama.com/download). The [quickstart](https://docs.ollama.com/quickstart) walks through it.
2. Pull the model:

```bash
ollama pull qwen3.5:4b
```

The model is Qwen 3.5 at 4 billion parameters. It handles tool calls, it's small enough for an ordinary computer, and it answers quickly. If your computer has room, `qwen3.5:9b` is twice the size, slower, and more careful.

The harness talks to Ollama's own chat API. Set `HARNESS_HOST`, `HARNESS_MODEL`, or `HARNESS_CONTEXT` to change the server, the model, or how many tokens the model may take in at once.

## Run the notebook

```bash
jupyter lab harness-engineering.ipynb
```

Run the cells from the top.

## Run the harness

```bash
python harness.py
```

Type to talk. Type `exit` to quit. Each line is marked:

| Mark | Meaning |
|---|---|
| `>` | input: what you typed |
| `~` | thinking: the model reasoning before it decides |
| `<` | output: the model's words |
| `$` | tool call: a command the model asked for |
| `\|_` | tool result: what the command printed |

## What this agent leaves out

This is the base agent, kept as small as it can be.

- **It keeps nothing between runs.** Each run starts fresh.
- **When its context fills up, it stops.** The server refuses a request that no longer fits, and the agent ends the conversation with a message instead of crashing.

Memory, summarizing a full context, and choosing what to keep are all context assembly work. Each one is a different `assemble`, swapped in and compared against this base on the same task. They come later.

## Compare agents

Each primitive is one function, so any one can be swapped while the other four stay the same:

| Primitive | Function |
|---|---|
| Input handling | `take_input()` |
| Context assembly | `assemble(events)` |
| Decision making | `decide(context)` |
| Output handling | `handle_output(message)` |
| Control flow | `run()` |

To bring in a primitive from another agent, write a function with the same name and inputs and assign it, for example `harness.assemble = my_assemble`. Then run the same task with each version and compare. The notebook ends with a worked example: one task run with this agent's context assembly, and again with one that hands the model only the latest thing that happened.

## Earlier versions

Fuller versions are in this repository's history: one where the agent manages its own memory file and summarizes a full context, and before that one with streaming, interrupts, sessions, and approval before commands.
