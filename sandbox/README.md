# Collections Ops Console

Use Python 3.11 or later and Git. Run these commands from the workspace root.

```powershell
python -m venv .runtime/venv
.runtime/venv/Scripts/python.exe -m pip install -r sandbox/requirements.txt
.runtime/venv/Scripts/python.exe sandbox/scripts/build.py
.runtime/venv/Scripts/python.exe sandbox/scripts/run.py
```

Open http://127.0.0.1:8100. Stop the server with Ctrl+C before resetting its runtime. The default runtime is `.runtime/sandbox`.

## Reset and select changes

```powershell
.runtime/venv/Scripts/python.exe sandbox/scripts/build.py --changes all
.runtime/venv/Scripts/python.exe sandbox/scripts/build.py --changes none
.runtime/venv/Scripts/python.exe sandbox/scripts/build.py --changes CR-01,CR-02
```

Use `--out <path>` with the build and run scripts to work with a different runtime. Building replaces an existing generated runtime at that path, including local commits, data, and logs.

## Verify

```powershell
.runtime/venv/Scripts/python.exe sandbox/scripts/snapshot.py
```

Run the runtime's test suite from its directory with `python -m pytest` using the environment that has the dependencies installed.
