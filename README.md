# Harness Engineering Notebook

Harness engineering is building the harness around a model so that the two together make an agent.

An agent is a system that exists and interacts within an environment, sensing and taking actions in pursuit of a goal. A language agent is a model with a harness built around it, the way a mind has a body. The model decides. The harness does everything else.

Every harness has to do four jobs around the model's one. Together they are the five functional primitives of agency. This notebook starts with the part that decides, a single call to a model running on your own computer, and builds the harness around it one primitive at a time. Each step's run shows what the agent still can't do, and that is the next thing built:

1. **Decision making**: one request to the model, and its reply streams back. It can only answer the question written into the code.
2. **Input handling**: a line the user types. Now it can hear, but it doesn't know where it is.
3. **Context assembly**: set everything that has happened before the model, each piece in the role the model expects: system, user, assistant, or tool. Now it knows where it is, but it can only talk.
4. **Output handling**: give it one tool, the shell, and carry out what it decides. Now it can act, but only once.
5. **Control flow**: loop until the model gives a final answer. Now it can pursue a goal.

By the end, every part of the definition is met.

The essay behind this is [Functional Primitives of Agency](https://chasedovey.github.io/writing/functional-primitives-of-agency/).

## Before you run it

This agent runs shell commands on your computer. Whatever the model asks for is run, with your permissions, with no check in between. Run it in a folder you can throw away, or in a container or virtual machine.

## What is here

| File | What it is |
|---|---|
| `harness-engineering.ipynb` | The notebook. It opens with a short slide deck on what an agent is and how one is designed, then five code cells write `harness.py`. It's saved with the output of a full run, so you can read what each step does before you run it. |
| `assets/harness-flipbook.html` | The slide deck. It also opens on its own in a browser. |
| `assets/*.png` | The diagram shown before each primitive. |
| `harness.py` | The harness the notebook writes: about 85 lines of code, standard library only. |

## What you need

- Python 3 with JupyterLab.
- About 3.3 GB of disk for the model and about 5 GB of free memory to run it.

The model runs on your own computer through [Ollama](https://ollama.com), so no account or key is needed.

1. Install Ollama from [ollama.com/download](https://ollama.com/download). The [quickstart](https://docs.ollama.com/quickstart) walks through it.
2. Pull the model:

```bash
ollama pull qwen3.5:4b-q4_K_M
```

The model is Qwen 3.5. It can call tools, and it's small enough to run on an ordinary computer. In its name, `4b` is 4 billion parameters, and `q4_K_M` means each of those numbers is squeezed down to about 4 bits so the model fits in less memory.

## Run the notebook

```bash
jupyter lab harness-engineering.ipynb
```

Run the cells from the top.

## Run the harness

```bash
python harness.py
```

Type to talk. Type `exit` to quit. The reply streams in as the model produces it. Each part is marked:

| Mark | Meaning |
|---|---|
| `>` | input: what you typed |
| `~` | thinking: the model reasoning before it decides |
| `<` | output: the model's words |
| `$` | tool call: a command the model asked for |
| `\|_` | tool result: what the command printed |

A model can only take in so much at once. If a conversation grows past that, the model's server refuses the next request, and the agent prints what the server said and ends the conversation.
