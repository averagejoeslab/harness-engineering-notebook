# Harness Engineering Notebook

Harness engineering is building the harness around a model so that the two together make an agent.

An agent is a system that exists and interacts within an environment, sensing and taking actions in pursuit of a goal. If that definition is right, an agent must do five things: accept inputs, assemble them into context, decide how to act, carry its actions into the environment, and loop back to do it again. These are the five functional primitives of agency. In a language agent, the model is the decision making part and the harness is the other four.

This notebook builds the smallest agent that has all five. It starts with a single call to a model and adds one primitive at a time:

1. **Decision making**: one request to the model, one response back.
2. **Input handling**: a line the user types.
3. **Output handling**: print the model's words and run its commands in the system's default shell.
4. **Control flow**: loop until the model gives a final answer.
5. **Context assembly**: tell the model which system it is on and give it a memory file, `~/.harness/MEMORY.md`, that it writes to with the shell.

The essay behind this is [Functional Primitives of Agency](https://chasedovey.github.io/writing/functional-primitives-of-agency/).

## Before you run it

This agent runs shell commands on your computer. Whatever the model asks for is run, with your permissions, with no check in between. Run it in a folder you can throw away, or in a container or virtual machine.

Real harnesses add sandboxing, tool permissions, and hooks that act as guardrails. This one leaves them out on purpose, to show the smallest version first. The notebook's last section says where each of those belongs.

## What is here

| File | What it is |
|---|---|
| `harness-engineering.ipynb` | The notebook. It opens with a short flipbook on what an agent is, then five code cells write `harness.py`. |
| `assets/harness-flipbook.html` | The flipbook, and the diagram shown before each primitive. |
| `harness.py` | The harness the notebook writes: about 60 lines of code, standard library only. |

## What you need

- Python 3 with JupyterLab.
- A server that speaks the Anthropic Messages API, and a key for it. The notebook uses `deepseek-flash` through DeepSeek's endpoint.

```bash
export HARNESS_MODEL=deepseek-flash
```

```bash
export HARNESS_HOST=https://api.deepseek.com/anthropic
```

```bash
export HARNESS_KEY=your-key
```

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
| `>` | your input |
| `<` | the model's reply |
| `$` | a command the model ran, followed by what it printed |

The agent's memory is `~/.harness/MEMORY.md`. It is read on every turn, and the agent writes to it with the shell. Because it lives in the agent's own folder, the memory is the same wherever you run the agent from.

## Compare agents

Each primitive is one function, so any one can be swapped while the other four stay the same:

| Primitive | Function |
|---|---|
| Input handling | `take_input()` |
| Context assembly | `assemble(messages)` |
| Decision making | `decide(context)` |
| Output handling | `handle_output(content)` |
| Control flow | `run()` |

To bring in a primitive from another agent, write a function with the same name and inputs and assign it, for example `harness.assemble = my_assemble`. Then run the same task with each version and compare. The notebook ends with a worked example: one task run with the memory file and without it.

## Earlier versions

The fuller harness, with streaming, interrupts, sessions, approval before commands, and compaction, is in this repository's history at the commit before this version. The first version, built on Ollama, is further back.
