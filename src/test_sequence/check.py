"""check(): every problem in a sequence file, each with its path and a message (L-4).

What the schema can't check is checked here: the `env-preset` table, Include / Exclude, deprecated fields, the
`T.<class>.…` naming the runner relies on, and, given the folder `release_dir` is relative to, each instance's
file and its overrides.
"""

from __future__ import annotations

import math
from pathlib import Path

from test_sequence.env_preset import EnvTable, parse_env_preset
from test_sequence.filters import TEMPERATURE, as_temperature, parse_filter
from test_sequence.instance_xml import InstanceFile, check_instance
from test_sequence.issues import Issue, has_errors
from test_sequence.model import ArrayOfTestSequence, TestInstance, TestSequence
from test_sequence.sequence_xml import parse_sequence, schema_issues
from test_sequence.values import parse_value


def check_text(data: str | bytes, release_root: Path | None = None) -> tuple[Issue, ...]:
    """Every problem in a sequence file's text: the schema's first, then the rest if the schema accepts it."""
    issues, _ = schema_issues(data)
    if issues:
        return issues
    return check(parse_sequence(data), release_root)


def check(model: ArrayOfTestSequence, release_root: Path | None = None) -> tuple[Issue, ...]:
    """Every problem in a sequence. Instance files are checked only when `release_root` is given: the folder
    each sequence's `release_dir` is relative to."""
    issues: list[Issue] = []
    files: dict[Path, tuple[InstanceFile | None, tuple[Issue, ...]]] = {}
    for index, sequence in enumerate(model.sequences):
        issues += _check_sequence(f"TestSequence[{index}]", sequence, release_root, files)
    return tuple(issues)


def release_path(sequence: TestSequence, release_root: Path) -> Path:
    return release_root / sequence.conditions.release_dir.replace("\\", "/")


def _check_sequence(prefix: str, sequence: TestSequence, release_root: Path | None,
                    files: dict[Path, tuple[InstanceFile | None, tuple[Issue, ...]]]) -> list[Issue]:
    table, issues = parse_env_preset(sequence.conditions.env_preset.text, f"{prefix}.Conditions.env-preset")
    out = list(issues)
    for gi, group in enumerate(sequence.groups):
        for ii, instance in enumerate(group.instances):
            path = f"{prefix}.TestGroup[{gi}].TestInstanceList[{ii}]"
            out += _check_instance(path, instance, table)
            if release_root is not None:
                out += _check_instance_file(path, instance, release_path(sequence, release_root), files)
    return out


def _check_instance(path: str, instance: TestInstance, table: EnvTable) -> list[Issue]:
    out: list[Issue] = []
    if instance.test_class is None or not instance.name.startswith("T."):
        out.append(Issue("error", f"{path}.TestInstanceName",
                         f"{instance.name!r} must have the form T.<test class>.…; the runner takes the class from its "
                         "second part"))
    for name, value in (("TestTime_secs", instance.time_secs), ("TestTime_mins", instance.time_mins),
                        ("TestTime_hours", instance.time_hours)):
        if value is not None and not math.isfinite(value):
            out.append(Issue("error", f"{path}.{name}", "Must be a finite number"))
    include_rows, include_issues = parse_filter(instance.include, f"{path}.Include")
    out += include_issues
    if include_rows:
        out.append(Issue("warning", f"{path}.Include",
                         "The runner doesn't apply Include; this instance runs at every condition not excluded"))
    rows, exclude_issues = parse_filter(instance.exclude, f"{path}.Exclude")
    out += exclude_issues
    temperatures = {c.temperature_c for c in table.conditions}
    for index, row in enumerate(rows):
        label = f"Row {index + 1}"
        if TEMPERATURE not in row:
            out.append(Issue("warning", f"{path}.Exclude", f"{label} has no Temperature, so it excludes nothing"))
            continue
        value = row[TEMPERATURE]
        temperature = as_temperature(value)
        if temperature is None:
            out.append(Issue("warning", f"{path}.Exclude", f"{label}: Temperature {value!r} isn't a number, so it "
                                                           "excludes nothing"))
        elif temperatures and temperature not in temperatures:
            out.append(Issue("info", f"{path}.Exclude", f"{label}: no condition is at {value} °C"))
        ignored = sorted(k for k in row if k != TEMPERATURE)
        if ignored:
            out.append(Issue("warning", f"{path}.Exclude", f"{label}: the runner excludes by Temperature only; "
                                                           f"{', '.join(ignored)} {'is' if len(ignored) == 1 else 'are'} "
                                                           "ignored"))
    for name, text in instance.deprecated_lists:
        if text.strip():
            use = "Include" if name.startswith("Include") else "Exclude"
            out.append(Issue("warning", f"{path}.{name}", f"{name} is deprecated and the runner doesn't apply it; "
                                                          f"use {use}"))
    return out


def _read_instance_file(file: Path) -> tuple[InstanceFile | None, tuple[Issue, ...]]:
    if not file.is_file():
        return None, ()
    try:
        data = file.read_bytes()
    except OSError as e:
        return None, (Issue("error", "", f"Can't be read: {e.strerror or e}"),)
    return check_instance(data, file.name)


def _check_instance_file(path: str, instance: TestInstance, folder: Path,
                         files: dict[Path, tuple[InstanceFile | None, tuple[Issue, ...]]]) -> list[Issue]:
    file = folder / f"{instance.name}.xml"
    if file not in files:
        files[file] = _read_instance_file(file)
    parsed, issues = files[file]
    where = f"{path}.TestInstanceName"
    if parsed is None and not issues:
        return [Issue("error", where, f"No instance file {file}")]
    out = [Issue(i.severity, where, f"{file.name}" + (f", line {i.line}" if i.line else "") + f": {i.message}")
           for i in issues]
    if parsed is None or has_errors(issues):
        return out
    if instance.test_class and parsed.test_class and instance.test_class != parsed.test_class:
        out.append(Issue("error", where, f"The name says the class is {instance.test_class}, but {file.name} has "
                                         f"test_class {parsed.test_class}"))
    if not instance.overrides:
        return out
    if parsed.inputs_in_python:
        out.append(Issue("info", f"{path}.TestInstanceOverrides",
                         "This instance's inputs are in a Python module, so only the station can check its overrides"))
        return out
    for oi, prop in enumerate(instance.overrides):
        opath = f"{path}.TestInstanceOverrides.prop[{oi}]"
        if prop.name is None or not all(prop.name.partition(".")[::2]):
            out.append(Issue("error", opath, f"The name {prop.name!r} must have the form SECTION.name"))
            continue
        section_name, _, name = prop.name.partition(".")
        section = parsed.section(section_name)
        target = section.prop(name) if section is not None else None
        if target is None:
            out.append(Issue("error", opath, f"{file.name} has no {name} in {section_name}"))
            continue
        if prop.value is None:
            out.append(Issue("error", opath, f"{prop.name} has no value"))
            continue
        result = parse_value(target.type_name, prop.value)
        if result.error:
            out.append(Issue("error", opath, f"{prop.name}: {result.error} ({target.type_name})"))
    return out

