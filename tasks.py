import os
import shlex
import sys

from invoke import Collection, task

HAS_COLORS: bool = (
    sys.stderr.isatty() or os.getenv("CLICOLOR_FORCE")
) and not os.getenv("NO_COLOR")


def apply_colors(msg: object, /, *, code: str) -> str:
    if HAS_COLORS:
        return f"\x1b[{code}m{msg}\x1b[0m"
    else:
        return str(msg)


def log_info(msg: object):
    print(
        apply_colors("INFO:", code="1;32"),
        apply_colors(msg, code="1"),
    )


@task
def test(ctx):
    check(ctx, format=False)
    # nextest is not only faster but isolates tests better
    # This is important when using unsafe code
    ctx.run("cargo nextest run --no-tests=pass --workspace", pty=True)
    # needed because nextest doesn't support doctests
    ctx.run("cargo test --doc --workspace", pty=True)
    # Run examples as well since we use them as a form of tests
    ctx.run("cargo run --example binary_trees")
    run_format(ctx, check=True)


MIRI_FLAGS = [
    "-Zmiri-tree-borrows",
    "-Zmiri-tree-borrows-no-precise-interior-mut",
    "-Zmiri-strict-provenance",
]


@task
def miri(ctx):
    check(ctx, format=False)
    env = {"MIRIFLAGS": " ".join(MIRI_FLAGS)}
    ctx.run("cargo +nightly miri run --example binary_trees", pty=True, env=env)


@task
def check(ctx, format=True):
    # For now we use cargo check instead of clippy
    ctx.run("cargo check --workspace --all-targets", pty=True)
    # don't check doclinks yet
    # ctx.run("cargo +nightly doc --document-private-items --no-deps --workspace --all-features")
    # by default, check formatting as well
    if format:
        run_format(ctx, check=True)


@task(name="format")
def run_format(ctx, check=False):
    verb = "Checking" if check else "Fixing"
    log_info(f"{verb} formatting")
    maybe_check = " --check" if check else ""
    maybe_fix = " --fix" if not check else ""
    ctx.run("cargo +nightly fmt --all" + maybe_check)
    ctx.run("tombi format" + maybe_check)
    # cargo-sort is currently disabled as it causes excessive rebase conflicts
    # ctx.run("cargo sort --grouped --no-format --workspace" + maybe_check)a

    # need python format for invoke.py
    ctx.run("ruff format" + maybe_check)
    ctx.run("ruff check --select=I" + maybe_fix)  # works like isort
    check_spelling(ctx, fix=False)


TYPOS_VER = "1.53"  # pinned to avoid update breakage


@task(name="typos")
def check_spelling(ctx, fix=False):
    maybe_write = " --write-changes" if fix else ""
    ctx.run(f"uvx typos@{TYPOS_VER}" + maybe_write)


ns = Collection(test, check, run_format, check_spelling, miri)
ns.configure(
    {
        "run": {
            "echo": True,
            "env": {"CLICOLOR_FORCE": "1" if HAS_COLORS else "0"},
        }
    }
)
