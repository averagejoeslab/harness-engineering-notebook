# Harness Engineering Notebook

Harness engineering is building the harness around a model so that the two together make an agent.

An agent is a system that exists and interacts within an environment, sensing and taking actions in pursuit of a goal. If that definition is right, an agent must do five things: accept inputs, assemble them into context, decide how to act, carry its actions into the environment, and loop back to do it again. These are the five functional primitives of agency. In a language agent, the model is the decision making part and the harness is the other four.

This notebook builds the smallest agent that has all five. It starts with a single call to a model and adds one primitive at a time:

1. **Decision making**: one request to a model running on your own computer, one response back.
2. **Input handling**: a line the user types.
3. **Output handling**: print the model's words and run its commands in the system's default shell.
4. **Control flow**: loop until the model gives a final answer.
5. **Context assembly**: tell the model which system it is on, give it a memory file that it manages itself with the shell, and summarize the conversation when the server says the model's context is full.

The essay behind this is [Functional Primitives of Agency](https://chasedovey.github.io/writing/functional-primitives-of-agency/).

## Before you run it

This agent runs shell commands on your computer. Whatever the model asks for is run, with your permissions, with no check in between. Run it in a folder you can throw away, or in a container or virtual machine.

Real harnesses add sandboxing, tool permissions, and hooks that act as guardrails. This one leaves them out on purpose, to show the smallest version first. The notebook's last section says where each of those belongs.

## What is here

| File | What it is |
|---|---|
| `harness-engineering.ipynb` | The notebook. It opens with a short flipbook on what an agent is, sets up the model, then five code cells write `harness.py`. |
| `assets/harness-flipbook.html` | The flipbook, and the diagram shown before each primitive. |
| `harness.py` | The harness the notebook writes: about 95 lines of code, standard library only. |

## What you need

- Python 3 with JupyterLab.
- About 6.6 GB of disk for the model and about 7 GB of free memory to run it.

The model runs on your own computer through [Ollama](https://ollama.com), so no account or key is needed. The notebook's Setup section has every Ollama command: install it, start it, download the model, and look at what you got. If you'd rather use a terminal, these are the same commands:

```bash
curl -fsSL https://ollama.com/install.sh | sh
```

```bash
ollama serve
```

```bash
ollama pull qwen3.5:9b
```

The first line is for Linux. On macOS use `brew install ollama`, and on Windows use `winget install Ollama.Ollama`.

The model is Qwen 3.5 at 9 billion parameters, the largest Qwen that handles tool calls and still runs on an ordinary computer. The copy Ollama gives you is already quantized to 4 bits, the smallest it comes in. On a slower or smaller computer, use `qwen3.5:4b`: it's half the size and roughly twice as fast, though less careful.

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

Type to talk. Type `exit` to quit. The model runs on your computer, so speed depends on it: a second or two per step with a good graphics card, around ten to twenty seconds without one. Each line is marked:

| Mark | Meaning |
|---|---|
| `>` | your input |
| `<` | the model's reply |
| `!` | a note from the harness, such as when it summarizes the conversation |
| `$` | a command the model ran, followed by what it printed |

## Memory

The agent has two kinds of memory.

- **Working memory** is the conversation. It lasts for one run.
- **Long-term memory** is the file `~/.harness/MEMORY.md`. It outlasts the run and is the same wherever you run the agent from.

The harness never reads or writes the long-term memory. It tells the agent how the file works, and the agent manages it with the shell: it appends one dated line to remember something, and it reads or searches the file to recall.

## When the context fills up

A model can only take in so much at once. The harness tells Ollama not to quietly drop the start of a conversation that has grown too long, so Ollama refuses the request and says the context is full.

When that happens, the harness asks the model to summarize everything before the newest step, puts the summary in that part's place, and tries again. The newest step stays as it is.

The limit is 16,384 tokens. Set `HARNESS_CONTEXT` lower to see it happen sooner.

## Compare agents

Each primitive is one function, so any one can be swapped while the other four stay the same:

| Primitive | Function |
|---|---|
| Input handling | `take_input()` |
| Context assembly | `assemble(messages)`, `compact(messages)` |
| Decision making | `decide(context)` |
| Output handling | `handle_output(message)` |
| Control flow | `run()` |

To bring in a primitive from another agent, write a function with the same name and inputs and assign it, for example `harness.assemble = my_assemble`. Then run the same task with each version and compare. The notebook ends with a worked example: one task run with the memory file and without it.

## Earlier versions

The fuller harness, with streaming, interrupts, sessions, approval before commands, and compaction, is in this repository's history at the commit before this version. The first version, built on Ollama, is further back.
