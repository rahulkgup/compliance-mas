from experiments.run import app
from typer.testing import CliRunner

runner = CliRunner()

for label, args in [
    ("help", ["--help"]),
    (
        "run_args",
        ["--scenario-dir", "bench/scenarios", "--out", "tmp_test2/out", "--baseline", "full"],
    ),
]:
    result = runner.invoke(app, args)
    print("LABEL", label)
    print("ARGS", args)
    print("EXIT", result.exit_code)
    print("STDOUT_REPR", repr(result.stdout))
    print("EXCEPTION_REPR", repr(result.exception))
    if result.exception is not None:
        print("EXCEPTION_TYPE", type(result.exception).__name__)
    print("---")
