# figtree

Figtree will help split a monolith (one big app) into microservices (several
small apps), step by step, without changing the app's language or framework.

This first piece is the **analyser**. It reads the code of a Java app and shows
which modules depend on each other. It uses no AI and never changes the app.

## Try it

You need Python 3.11 or newer. On Windows, in PowerShell:

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\figtree path\to\app\src\main\java --modules-in com.shop.modules
```

On Linux or macOS, use `python3 -m venv .venv` and `.venv/bin/` instead.

`--modules-in` is the package that holds one sub-package per module. For
BuildFlow ERP it is `com.buildflow.erp.domain`.

Run the tests with `.venv\Scripts\python -m pytest`.

## Read the result

- **MODULES**: a module used by few others is usually easier to move out.
  Names in brackets, such as `(common)`, are shared code, not business modules.
- **WHO NEEDS WHOM**: `orders -> stock` means orders needs stock. Higher
  numbers mean the two are harder to separate.
- **TABLES**: each database table, the module that declares it, and the other
  modules that touch it. A shared table needs a plan before a split.

## Read the code

Read the files in this order:

1. `src/figtree/java_reader.py` turns each Java file into simple facts.
2. `src/figtree/code_map.py` joins those facts into a map of modules.
3. `src/figtree/cli.py` prints the map.
4. `tests/test_analyser.py` checks all of this on a tiny made-up shop.

## What it can't see yet

- It counts a call only when the object is a field of the class, as in
  `stockService.remove(3)`. Other calls still show up as imports.
- It finds tables through `@Table(name = "...")` and repositories. It misses
  tables without that annotation, and tables named only inside SQL queries.
- It doesn't know which calls share a database transaction.
- It reads the code, not the running app, so it can't tell which module is busy.
