"""Command line of ``python -m test_pioneer``.

``-e/--execute_yaml`` executes a workflow and always exits 0 unless it raises, as it always has.
``run`` executes one or more and exits with their result. ``validate`` checks workflow files
without executing them, ``compare`` shows what changed since the runs before, ``schema`` prints
the workflow JSON Schema and ``init`` creates a starter project.

No command writes to a path taken from the command line except below the directories the
workflow or its options name for artifacts and reports.
"""
from __future__ import annotations

import argparse
import glob
import json
import sys
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from yaml import YAMLError

from test_pioneer.artifacts.context import KEEP_POLICIES, new_run_id, slug
from test_pioneer.artifacts.session import RunOptions
from test_pioneer.executor.pioneer_executor import execute_yaml
from test_pioneer.executor.step_listing import describe_steps
from test_pioneer.executor.workflow_file import plan_workflow
from test_pioneer.models.diagnostic import Diagnostic, Severity, ValidationResult, format_path
from test_pioneer.models.result import RunResult, Status, StepResult
from test_pioneer.project.create_template_structure import create_template_dir
from test_pioneer.report.formats import REPORT_FORMATS
from test_pioneer.report.history import compare_reports, render_markdown_comparison, render_text
from test_pioneer.schema import SCHEMA_VERSION, get_yaml_schema
from test_pioneer.utils.exception.exceptions import ExecutorException, WrongInputException, YamlException
from test_pioneer.validation import LintOptions, lint_yaml

EXIT_OK = 0
EXIT_INVALID = 1
EXIT_RUN_FAILED = 1
# As a file argument of validate: read the workflow from standard input.
STDIN = "-"
STDIN_NAME = "<stdin>"
STARTER_DIR = ".TestPioneer"


def _report_formats(text: str) -> list[str]:
    """Parse ``--report_formats``: ``json,html``, a single format, or ``none``."""
    names = [name.strip() for name in text.split(",") if name.strip()]
    if names == ["none"]:
        return []
    if not names or any(name not in REPORT_FORMATS for name in names):
        raise argparse.ArgumentTypeError(
            f"expected {', '.join(REPORT_FORMATS)} separated by commas, or none; got {text!r}")
    return names


def _tags(text: str) -> list[str]:
    """Parse ``--tags`` and ``--skip_tags``: names separated by commas."""
    names = [name.strip() for name in text.split(",") if name.strip()]
    if not names:
        raise argparse.ArgumentTypeError(f"expected tags separated by commas; got {text!r}")
    return names


def _add_run_arguments(run: argparse.ArgumentParser) -> None:
    run.add_argument("files", nargs="+", metavar="file",
                     help="workflow YAML file to execute; several run one after the other, each with its own "
                          "folder below the report directory")
    run.add_argument("--dry_run", action="store_true",
                     help="list the steps that would run, and run none of them")
    run.add_argument("--run_id", help="name of this run (default: generated); with several files -1, -2 and so on "
                                      "is added")
    run.add_argument("--artifacts_path", help="directory that receives <run-id>/ "
                                              "(default: the workflow's artifacts_path, else artifacts)")
    run.add_argument("--keep_artifacts", choices=KEEP_POLICIES,
                     help="what is kept when the run ends (default: the workflow's keep_artifacts, else on_failure)")
    run.add_argument("--report_path", help="directory of the consolidated report "
                                           "(default: the workflow's report_path, else report)")
    run.add_argument("--report_formats", type=_report_formats, metavar="FORMATS",
                     help=f"comma-separated report formats out of {', '.join(REPORT_FORMATS)}, or none "
                          "(default: the workflow's report_formats, else json,html)")
    run.add_argument("--tags", type=_tags, default=[], metavar="TAGS",
                     help="run only the steps with one of these comma-separated tags, and those without tags")
    run.add_argument("--skip_tags", type=_tags, default=[], metavar="TAGS",
                     help="leave out the steps with one of these comma-separated tags")


def _add_validate_arguments(validate: argparse.ArgumentParser) -> None:
    validate.add_argument("files", nargs="+",
                          help="workflow YAML files to check; - reads one from standard input (UTF-8)")
    validate.add_argument("--format", choices=("text", "json"), default="text", help="output format")
    validate.add_argument("--strict", action="store_true", help="treat warnings as errors")
    validate.add_argument("--base_dir", help="directory that script paths in the workflow are relative to "
                                             "(default: the current directory)")
    validate.add_argument("--no_file_check", action="store_true",
                          help="do not check that the referenced scripts and folders exist")


def build_parser() -> argparse.ArgumentParser:
    """Return the argument parser of ``python -m test_pioneer``."""
    parser = argparse.ArgumentParser(
        prog="python -m test_pioneer",
        description="TestPioneer - Automation test framework for CI/CD",
    )
    parser.add_argument("-e", "--execute_yaml", type=str, help="choose yaml file to execute")
    commands = parser.add_subparsers(dest="command", metavar="{run,validate,compare,schema,init}")
    _add_run_arguments(commands.add_parser(
        "run", help="execute workflows and exit with their result",
        description="Execute one or more workflows. Exits 0 when every run passed and 1 when one did not. "
                    "Programs a workflow opened and did not close are closed when it ends.",
    ))
    _add_validate_arguments(commands.add_parser(
        "validate", help="check workflow files without executing them",
        description="Check workflow files against the schema and the lint rules. Exits 1 on an error.",
    ))
    compare = commands.add_parser(
        "compare", help="show what changed since the runs before",
        description="Compare the newest run of each workflow with the runs before it: new failures, flaky tests "
                    "and slower steps.",
    )
    compare.add_argument("files", nargs="+", metavar="file", help="JSON reports or manifests of the runs, in any order")
    compare.add_argument("--format", choices=("text", "json", "markdown"), default="text", help="output format")
    compare.add_argument("--fail_on_new", action="store_true", help="exit 1 when there is a new failure")
    commands.add_parser("schema", help="print the workflow JSON Schema")
    commands.add_parser("init", help=f"create a starter project in {STARTER_DIR}",
                        description=f"Create {STARTER_DIR} in the current directory, with a workflow that runs as it "
                                    "is. Exits 1 when it is there already.")
    return parser


def _expanded(paths: Sequence[str]) -> list[str]:
    """Replace patterns such as ``tests/*.yaml`` by the files they match, as not every shell does it."""
    files: list[str] = []
    for path in paths:
        # The user names the files to run; only their names are read here.
        is_pattern = glob.has_magic(path) and not Path(path).exists()
        matches = sorted(glob.glob(path)) if is_pattern else []  # NOSONAR
        files += matches or [path]
    return files


def _format_line(source: str, item: Diagnostic) -> str:
    """Render one diagnostic as ``file:line:column: severity: path: message [code]``."""
    place = source if item.line is None else f"{source}:{item.line}:{item.column}"
    return f"{place}: {item.severity.value}: {format_path(item.path)}: {item.message} [{item.code}]"


def _print_text(results: Sequence[ValidationResult]) -> None:
    errors = warnings = 0
    for result in results:
        errors += len(result.errors)
        warnings += len(result.warnings)
        for item in result.diagnostics:
            print(_format_line(result.source or STDIN_NAME, item))
    print(f"Checked {len(results)} file(s): {errors} error(s), {warnings} warning(s)")


def _print_json(results: Sequence[ValidationResult], passed: bool) -> None:
    report = {
        "schema_version": SCHEMA_VERSION,
        "ok": passed,
        "files": [result.to_dict() for result in results],
    }
    print(json.dumps(report, indent=2))


def _lint_stdin(options: LintOptions) -> ValidationResult:
    """Check the workflow on standard input: an editor's buffer that is not saved yet."""
    binary = getattr(sys.stdin, "buffer", None)
    try:
        # Read as bytes where possible: the console's own encoding would garble UTF-8 text.
        text = binary.read().decode("utf-8") if binary is not None else sys.stdin.read()
    except UnicodeDecodeError as error:
        problem = Diagnostic(Severity.ERROR, "yaml-unreadable", f"standard input is not UTF-8: {error}",
                             source="yaml")
        return ValidationResult((problem,), STDIN_NAME)
    return ValidationResult(lint_yaml(text, "String", options).diagnostics, STDIN_NAME)


def _validate(args: argparse.Namespace) -> int:
    options = LintOptions(
        base_dir=Path(args.base_dir) if args.base_dir else None,
        check_files=not args.no_file_check,
    )
    results = [_lint_stdin(options) if path == STDIN else lint_yaml(path, options=options)
               for path in args.files]
    passed = all(result.ok and not (args.strict and result.warnings) for result in results)
    if args.format == "json":
        _print_json(results, passed)
    else:
        _print_text(results)
    return EXIT_OK if passed else EXIT_INVALID


def _step_problem(step: StepResult) -> str:
    """Describe a step that did not pass in one line: only the first one of its message."""
    reason = (step.message or "").strip().partition("\n")[0]
    return f"  {step.name} {step.status.value}" + (f": {reason}" if reason else "")


def _run_summary(result: RunResult) -> str:
    """Describe a finished run in one line, followed by one per step that did not pass and per report file."""
    counts = result.summary()
    line = f"Run {result.run_id} {result.status.value}: {counts['total']} runner execution(s)"
    by_status = [f"{counts[status.value]} {status.value}" for status in Status if counts[status.value]]
    if by_status:
        line += f" ({', '.join(by_status)})"
    if result.artifact_dir is not None:
        line += f"; artifacts: {result.artifact_dir}"
    cases = result.case_summary()
    if cases["total"]:
        line += f"; {cases['total']} recorded test(s), {cases['failed'] + cases['error']} not passed"
    flaky = result.flaky_steps()
    if flaky:
        line += f"; {len(flaky)} flaky step(s): {', '.join(step.name for step in flaky)}"
    problems = [_step_problem(step) for step in result.steps if step.status in (Status.FAILED, Status.ERROR)]
    return "\n".join([line, *problems, *(f"Report: {path}" for path in result.reports)])


def _run_file(path: str, options: RunOptions) -> bool:
    """Execute one workflow, print its summary and return whether it passed."""
    result = execute_yaml(path, options=options)
    for warning in result.warnings:
        print(f"warning: {warning}", file=sys.stderr)
    print(_run_summary(result))
    return result.status is Status.PASSED


def _folder_names(paths: Sequence[str]) -> list[str]:
    """Return a name for each workflow file, numbered where two would be the same."""
    names: list[str] = []
    for path in paths:
        stem = slug(Path(path).stem, "workflow")
        name, number = stem, 1
        while name.lower() in {taken.lower() for taken in names}:
            number += 1
            name = f"{stem}-{number}"
        names.append(name)
    return names


def _run_files(paths: Sequence[str], options: RunOptions) -> int:
    """Execute several workflows. One that cannot be executed does not keep the others from running."""
    passed = 0
    run_id = options.run_id or new_run_id()
    for number, (path, name) in enumerate(zip(paths, _folder_names(paths), strict=True), start=1):
        print(f"== {path}")
        try:
            file_options = replace(options, run_id=f"{run_id}-{number}", report_folder=name)
            passed += _run_file(path, file_options)  # NOSONAR  # replace() returns RunOptions, as mypy knows
        except Exception as error:  # noqa: BLE001  # pylint: disable=broad-exception-caught  # the next one runs
            print(f"error: {path}: {error!r}", file=sys.stderr)
    print(f"{passed} of {len(paths)} workflow(s) passed")
    return EXIT_OK if passed == len(paths) else EXIT_RUN_FAILED


def _dry_run(paths: Sequence[str], options: RunOptions) -> int:
    """List the steps of each workflow without running them."""
    status = EXIT_OK
    for path in paths:
        print(f"== {path}")
        try:
            print("\n".join(describe_steps(plan_workflow(path, tags=options.tags, skip_tags=options.skip_tags))))
        except (YamlException, YAMLError, OSError, ValueError) as error:
            print(f"error: {path}: {error}", file=sys.stderr)
            status = EXIT_RUN_FAILED
    return status


def _run(args: argparse.Namespace) -> int:
    options = RunOptions(run_id=args.run_id, artifacts_path=args.artifacts_path,
                         keep_artifacts=args.keep_artifacts, report_path=args.report_path,
                         report_formats=args.report_formats, close_programs=True,
                         tags=args.tags, skip_tags=args.skip_tags)
    if args.dry_run:
        return _dry_run(args.files, options)
    if len(args.files) > 1:
        return _run_files(args.files, options)
    return EXIT_OK if _run_file(args.files[0], options) else EXIT_RUN_FAILED


def _init() -> int:
    if Path(STARTER_DIR).exists():
        print(f"error: {STARTER_DIR} is there already; nothing was changed", file=sys.stderr)
        return EXIT_INVALID
    create_template_dir(parent_name=STARTER_DIR)
    workflow = f"{STARTER_DIR}/{STARTER_DIR}.yml"
    print(f"Created {workflow}. Run it with: python -m test_pioneer run {workflow}")
    return EXIT_OK


def _compare(args: argparse.Namespace) -> int:
    try:
        comparisons = compare_reports(args.files)
    except WrongInputException as error:
        print(f"error: {error}", file=sys.stderr)
        return EXIT_INVALID
    if args.format == "json":
        print(json.dumps([comparison.to_dict() for comparison in comparisons], indent=2))
    else:
        render = render_text if args.format == "text" else render_markdown_comparison
        print("\n".join(map(render, comparisons)), end="")
    new_failures = any(comparison.new_failures for comparison in comparisons)
    return EXIT_RUN_FAILED if args.fail_on_new and new_failures else EXIT_OK


def _schema() -> int:
    sys.stdout.write(json.dumps(get_yaml_schema(), indent=2) + "\n")
    return EXIT_OK


def _keep_output_printable() -> None:
    """Escape characters the console encoding lacks instead of failing on them."""
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if callable(reconfigure):
        reconfigure(errors="backslashreplace")


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command line and return the process exit code."""
    args = build_parser().parse_args(argv)
    _keep_output_printable()
    if "files" in args:
        args.files = _expanded(args.files)
    if args.command == "run":
        return _run(args)
    if args.command == "validate":
        return _validate(args)
    if args.command == "compare":
        return _compare(args)
    if args.command == "schema":
        return _schema()
    if args.command == "init":
        return _init()
    if args.execute_yaml:
        execute_yaml(args.execute_yaml)
        return EXIT_OK
    raise ExecutorException(
        "execute_yaml have no argument, usage: python -m test_pioneer -e <filepath>")
