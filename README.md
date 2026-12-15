# Harness Engineering Notebook

Harness engineering is building the body of an agent.

An agent is a system within an environment that senses and acts in pursuit of a goal. The mind of the agent is a model. The body is everything around it: the harness. A harness is a wrapper around a model request and response.

This notebook builds an agent harness CLI one functional primitive at a time. There are five functional primitives of agency. The model is the decision maker, and the harness is the other four. They are built in the order the code needs:

1. **Decision making**: the model decides. One request to it, one response back, streamed or whole.
2. **Input handling**: what comes in from outside, at any moment. Every input is a request payload.
3. **Output handling**: what goes out. Payloads as they are, or marks at a terminal, and the shell the model acts through.
4. **Control flow**: input > model > output, and repeat.
5. **Context assembly**: what the model is told. Who it is, where it is, what it remembers.

In a running agent the cycle goes input handling > context assembly > decision making > output handling, and control flow runs the repeat. A command going out is output handling. Its result coming back is input handling, and control flow is what carries it around.

The essay behind these names is [Functional Primitives of Agency](https://chasedovey.github.io/writing/functional-primitives-of-agency/).

Each primitive is a diagram, a code cell that adds to `harness.py`, and a cell that runs it and shows the request and the response.

## What is here

| File | What it is |
|---|---|
| `harness-engineering.ipynb` | The notebook. Its five code cells write `harness.py`. |
| `assets/harness-flipbook.html` | The flipbook the notebook opens with, and the diagrams it shows before each primitive. |
| `harness.py` | The harness the notebook's code cells write, as one file. Standard library only. |

## What you need

- Linux, macOS, or WSL.
- Python 3 with JupyterLab and `ipywidgets`.
- A server that speaks the Anthropic Messages API, and a key for it. The notebook uses `deepseek-flash` through DeepSeek's endpoint.

The harness speaks the provider's own payloads: Anthropic Messages requests go in, and responses or stream events come out, as they are.

The model and the server are set with two environment variables, which the notebook's Setup cell sets. The key is a third, which you set yourself before starting Jupyter or the harness. It is not in the notebook.

```bash
export HARNESS_MODEL=deepseek-flash
export HARNESS_HOST=https://api.deepseek.com/anthropic
export HARNESS_KEY=your-key
```

## Run the notebook

```bash
export HARNESS_KEY=your-key
jupyter lab harness-engineering.ipynb
```

Run the cells from the top. The first cell defines the helpers the notebook uses to show the flipbook, the diagrams, each request and response, and a terminal inside a cell.

## Run the harness

```
usage: harness.py [-h] [-r ID] [-a] [-m MODEL] [-H HOST] [prompt]

positional arguments:
  prompt                one input: answer it and exit

options:
  -h, --help            show this help message and exit
  -r ID, --resume ID    continue a session, or start one with this id
  -a, --auto            run commands without asking
  -m MODEL, --model MODEL
                        model to use (or set HARNESS_MODEL)
  -H HOST, --host HOST  server to reach (or set HARNESS_HOST)
```

**Interactive**, at a terminal:

```bash
python harness.py
```

Type to talk. Type while it works to interrupt. `exit` to quit. The display uses one mark per line:

| Mark | Meaning |
|---|---|
| `>` | your input |
| `~` | the model thinking |
| `$` | a command the model wants to run |
| `?` | approval: `y` runs it, anything else refuses it |
| `\|_ =` | the command's output |
| `<` | the model's reply |

**Non-interactive**, with a prompt or piped input. Request payloads go in, response payloads come out, one JSON object per line:

```bash
python harness.py -a "Say hello."
echo '{"messages": [{"role": "user", "content": "Say hello."}], "stream": false}' | python harness.py -a
```

The payload's own `stream` field chooses a streamed or a whole response.

## Sessions and memory

Each run is a session, a folder under `~/.harness/<id>/`. A new session is created unless `-r ID` names one.

- `working.jsonl`: what the model has in mind. It is sent with every request.
- `episodic.jsonl`: everything that happened, one line per episode, `{"idx": 1, "messages": [...]}`. It only grows. The model reads it with the shell.

When the server says a request is larger than the model's context, the harness replaces working memory with the model's own summary of it and sends the request again.

## What the model is told

Every request ends with a line that is the model's sense of itself: the episode it is in, the folder it is in, and how much of its context is used. The count comes from the server's token counting endpoint, and the total from the server's model list.

```
[ episode 3 | /path/to/folder | 1375 of 655360 tokens ]
```

The harness tells the model three other things, and the system prompt says what each means:

- `[Interrupt]`: new input from the user stopped it mid-thought, mid-reply or mid-command. What it had so far is kept.
- `[Denial]`: the result of a command the user refused.
- `[Compacted]`: the conversation outgrew its context and was replaced by a summary.

`exit` from the user goes to the model as input, and its answer is the last of the run.

## The Ollama version

The first version of this notebook used a local model served by Ollama and Ollama's own payloads. It is in this repository's history, at the commit before the `anthropic-messages` branch was merged.
