# Pipeline code

`generate.py` (v0.3) reads the requirements in `data/specs/`, asks Claude to design test cases for each one, and saves a run file in `eval/runs/`.

## Setup

```
pip install -r requirements.txt
export ANTHROPIC_API_KEY="your-key"      # Windows PowerShell: $env:ANTHROPIC_API_KEY="your-key"
```

Never commit your API key. `.env` is already in `.gitignore`.

## Run

```
python src/generate.py --dry-run             # check parsing, no API call, no cost
python src/generate.py --only REQ-001 SYN-001   # try two requirements first
python src/generate.py                       # all requirements
```

Set `CLAUDE_MODEL` to try a different model.
