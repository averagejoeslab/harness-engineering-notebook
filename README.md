# Harness Engineering Notebook

Harness engineering is building the harness around a model so that the two together make an agent.

An agent is a system that exists and interacts within an environment, sensing and taking actions in pursuit of a goal. If that definition is right, an agent must do five things: accept inputs, assemble them into context, decide how to act, carry its actions into the environment, and loop back to do it again. These are the five functional primitives of agency. In a language agent, the model is the decision making part and the harness is the other four.

This notebook builds the smallest agent that has all five. It starts with a single call to a model and adds one primitive at a time:

1. **Decision making**: one request to a model running on your own computer, one response back.
2. **Input handling**: a line the user types.
3. **Output handling**: print the model's words and run its commands in the system's default shell.
4. **Control flow**: loop until the model gives a final answer.
5. **Context assembly**: tell the model which system it is on, give it a memory file that it manages itself with the shell, and summarize the conversation when the model's context fills up.

The essay behind this is [Functional Primitives of Agency](https://chasedovey.github.io/writing/functional-primitives-of-agency/).

## Before you run it

This agent runs shell commands on your computer. Whatever the model asks for is run, with your permissions, with no check in between. Run it in a folder you can throw away, or in a container or virtual machine.

Real harnesses add sandboxing, tool permissions, and hooks that act as guardrails. This one leaves them out on purpose, to show the smallest version first. The notebook's last section says where each of those belongs.

## What is here

| File | What it is |
|---|---|
| `harness-engineering.ipynb` | The notebook. It opens with a short flipbook on what an agent is, then five code cells write `harness.py`. |
| `assets/harness-flipbook.html` | The flipbook, and the diagram shown before each primitive. |
| `harness.py` | The harness the notebook writes: about 90 lines of code, standard library only. |

## What you need

- Python 3 with JupyterLab.
- [Ollama](https://ollama.com), which runs the model on your own computer. No account or key is needed.
- About 6.6 GB of disk for the model and about 8 GB of free memory to run it.

Install Ollama from [ollama.com/download](https://ollama.com/download) on macOS or Windows. On Linux:

```bash
curl -fsSL https://ollama.com/install.sh | sh
```

Then pull the model:

```bash
ollama pull qwen3.5:9b
```

The model is Qwen 3.5 at 9 billion parameters, the largest Qwen that handles tool calls and still runs on an ordinary computer. On a smaller computer, pull `qwen3.5:4b` instead and set the model name:

```bash
export HARNESS_MODEL=qwen3.5:4b
```

The harness talks to Ollama in the Anthropic message format, so it also works with any other server that speaks it. Set `HARNESS_HOST`, `HARNESS_MODEL`, and `HARNESS_KEY` to point it elsewhere.

## Run the notebook

```bash
jupyter lab harness-engineering.ipynb
```

Run the cells from the top.

## Run the harness

```bash
python harness.py
```

Type to talk. Type `exit` to quit. The model runs on your computer, so each turn can take a while, from a few seconds with a good graphics card to a minute without one. Each line is marked:

| Mark | Meaning |
|---|---|
| `>` | your input |
| `~` | the model thinking |
| `<` | the model's reply |
| `!` | a note from the harness, such as when it summarizes the conversation |
| `$` | a command the model ran, followed by what it printed |

## Memory

The agent has two kinds of memory.

- **Working memory** is the conversation. It lasts for one run.
- **Long-term memory** is the file `~/.harness/MEMORY.md`. It outlasts the run and is the same wherever you run the agent from.

The harness never reads or writes the long-term memory. It tells the agent how the file works, and the agent manages it with the shell: it appends one dated line to remember something, and it reads or searches the file to recall.

## When the context fills up

A model can only take in so much at once. When the conversation outgrows that, the harness asks the model to summarize the conversation and replaces the conversation with the summary. It does this when the model's server signals that the context is full, either by refusing the request or by cutting the reply short.

Ollama's default context is small, about 4,000 tokens, so this happens quickly. To give the agent more room, raise the context length in Ollama's settings, or start it with a larger one:

```bash
OLLAMA_CONTEXT_LENGTH=16384 ollama serve
```

One thing to know: when a conversation is too long, Ollama may quietly leave out the oldest messages before the harness gets a signal. The summary can only cover what the model still saw.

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
