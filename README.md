# Automatio for Espanso

An [Espanso](https://espanso.org) package that brings web search, a page reader and an AI agent from [Automatio](https://automatio.ai) into every text field.

```sh
espanso install automatio --git https://github.com/automatio-co/automatio-espanso --external
```

What it does, how to set it up and what it sends: [package/README.md](package/README.md).

## Tests

- `python3 tests/test_commands.py` runs the package's commands as Espanso runs them, in every shell found on the computer, against a stand-in API. GitHub Actions does it on Linux, macOS and Windows.
- `bash tests/real_espanso.sh` types the triggers in a text field while the real Espanso runs (Linux with X11).

MIT licence. Questions: support@automatio.ai
