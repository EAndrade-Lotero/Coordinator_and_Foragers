# Agent Instructions

This repository contains a PsyNet experiment for the Coordinator and Foragers
research project.

## Working Contract

- Read `README.md`, `docs/INSTALL.md`, and `docs/RUN.md` before changing runtime
  behavior.
- Prefer small, reviewable diffs.
- Preserve experiment semantics unless the user explicitly asks for a design
  change.
- Do not edit generated dependency files, Docker helper scripts, static maps,
  media assets, or `reward_approximator.pkl` unless the task is specifically
  about those files.
- Treat raw exports and participant data as immutable evidence. Do not rewrite
  or clean raw data in place.

## Commands

- Lightweight setup check: `just setup`
- Fast smoke check: `just smoke`
- Full PsyNet/Docker test: `just test`
- Local PsyNet debug run: `just run`
- Lightweight lint/syntax check: `just lint`
- Create a run-note template: `just artifact-note <label>`

Full PsyNet commands require Docker Desktop and the repository Docker helpers.
The smoke command intentionally avoids Docker and only verifies that top-level
Python files parse under Python 3.11.

## Artifact Rule

A session is done only when it produces at least one durable artifact:

- a commit,
- a reproducible run note under `docs/`,
- a figure,
- a paper/report section,
- a bug note with exact command and output,
- or an experiment result with enough context to rerun it.

## Style

- Keep comments sparse and useful.
- Prefer explicit experiment parameters over hidden defaults.
- Keep notebook exploration separate from experiment runtime changes.
- Record command, result, date, machine context, and next action in run notes.
