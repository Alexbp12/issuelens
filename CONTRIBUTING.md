# Contributing to IssueLens

Thank you for your interest in contributing! Here's how to get started.

## Prerequisites

- Python 3.9 or higher
- Git

## Local Setup

1. Fork this repository and clone your fork:
```bash
   git clone https://github.com/<your-username>/issuelens.git
   cd issuelens
```

2. Create a virtual environment and install dependencies:
```bash
   python3 -m venv .venv
   source .venv/bin/activate      # On Windows: .venv\Scripts\activate
   pip install -r requirements.txt
```

3. (Optional) Set your GitHub token for higher API rate limits:
```bash
   export GITHUB_TOKEN=your_token_here
```

4. Run the app:
```bash
   uvicorn app.main:app --reload
```
   Then open: http://127.0.0.1:8000

## Making Changes

1. Create a new branch for your work:
```bash
   git checkout -b your-branch-name
```

2. Make your changes and commit with a descriptive message:
```bash
   git commit -m "docs: add contributing guide"
```

3. Push your branch and open a Pull Request against `main`.

## Guidelines

- Keep PRs focused: one change per PR.
- Describe what you changed, why, and how you tested it.
- Be respectful and constructive in all interactions.