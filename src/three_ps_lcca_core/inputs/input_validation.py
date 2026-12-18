"""Check an input dict against a schema and return a clean copy of it.

A schema is a dict with the same keys as the input. Each value is either
- a rule, made with number(), yes_no(), text() or number_list(), or
- another schema dict, for a block inside the block.

Every problem is collected, so the user sees all of them in one run, each on one
line with the full path of its key, for example:

    use_stage.major.repair.cost_per_repair: must be >= 0, got -5

Rules are plain dicts, so a schema can also be saved as JSON (for a form or the docs).

Checks that compare several fields of a block (for example percentages that must add
up to 100) are not rules. They are passed to validate_at() and run only when every
field of the block is fine. Each returns a list of problems: (field, text), where
field is None when the problem is about the whole block.
"""
import math
import sys

# Largest size of a number, either sign. Bigger values make the results overflow to inf.
MAX_NUMBER = 1e15
# Longest text value
MAX_TEXT_LENGTH = 100
# Longest bad value shown in an error message
SHOWN_LENGTH = 50


def shown(value):
    """The value as text for an error message, cut to SHOWN_LENGTH characters."""
    try:
        text = repr(value)
    except ValueError:
        # Python 3.11+ will not turn a whole number of more than 4300 digits into text
        return "a whole number with more than 4300 digits"
    return text if len(text) <= SHOWN_LENGTH else text[:SHOWN_LENGTH] + "..."


def is_finite_number(value):
    """A real, finite number. True and False do not count."""
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        # math.isfinite fails on very large whole numbers, and one above the largest float
        # (about 1.8e308) cannot be turned into a float for the calculation
        return abs(value) <= sys.float_info.max
    return isinstance(value, float) and math.isfinite(value)


# --- Rules: one per field. A rule is a dict with a "type" text, for example
# {"type": "number", "min": 0, ...}. A block is a dict of rules, so its values are dicts. ---

def is_rule(schema_value):
    return isinstance(schema_value, dict) and isinstance(schema_value.get("type"), str)


def number(min=None, above=None, max=None, optional=False):
    """A finite number, of any sign unless limited.
    min and max are allowed values; above is not (the value must be more than it).
    optional: may be left out or None, and is then None in the clean copy."""
    return {"type": "number", "min": min, "above": above, "max": max, "optional": optional}


def yes_no():
    return {"type": "yes_no"}


def text():
    return {"type": "text"}


def number_list(example=""):
    """A list of finite numbers. example is shown in brackets in the error message,
    for example "for example [0.1, 0.1]"."""
    return {"type": "number_list", "example": example}


# --- Checking ---

def size_problem(value):
    """The text of the problem of a number that is too big, or None."""
    if abs(value) > MAX_NUMBER:
        return f"must be between -{MAX_NUMBER:g} and {MAX_NUMBER:g}, got {shown(value)}"
    return None


def range_problem(value, rule):
    """The text of the range problem of a number, or None when it is in range."""
    low, high, above = rule["min"], rule["max"], rule["above"]
    if low is not None and high is not None:
        if not low <= value <= high:
            return f"must be between {low} and {high}, got {value!r}"
    elif low is not None and value < low:
        return f"must be >= {low}, got {value!r}"
    elif high is not None and value > high:
        return f"must be <= {high}, got {value!r}"
    if above is not None and value <= above:
        return f"must be > {above}, got {value!r}"
    return None


def check_value(value, rule, path, errors):
    """Check one value against its rule. Returns the value for the clean copy."""
    kind = rule["type"]
    if kind == "yes_no":
        if not isinstance(value, bool):
            errors.append(f"{path}: must be True or False, got {shown(value)}")
    elif kind == "text":
        if not isinstance(value, str):
            errors.append(f"{path}: must be text, got {shown(value)}")
        elif len(value) > MAX_TEXT_LENGTH:
            errors.append(f"{path}: must be at most {MAX_TEXT_LENGTH} characters, got {len(value)} characters")
    elif kind == "number_list":
        if not isinstance(value, list):
            example = f" ({rule['example']})" if rule["example"] else ""
            errors.append(f"{path}: must be a list of numbers{example}, got {shown(value)}")
            return value
        for index, item in enumerate(value):
            if not is_finite_number(item):
                errors.append(f"{path}[{index}]: must be a finite number, got {shown(item)}")
            elif size_problem(item):
                errors.append(f"{path}[{index}]: {size_problem(item)}")
        return list(value)
    elif kind == "number":
        if value is None and rule["optional"]:
            return None
        if isinstance(value, list):
            errors.append(f"{path}: must be one number, not a list, got {shown(value)}")
        elif not is_finite_number(value):
            errors.append(f"{path}: must be a finite number, got {shown(value)}")
        else:
            problem = size_problem(value) or range_problem(value, rule)
            if problem:
                errors.append(f"{path}: {problem}")
    else:
        # A mistake in the schema, not in the input
        raise ValueError(f"{path}: unknown rule type {kind!r}")
    return value


def validate(value, schema, path, errors):
    """Check a block against its schema. Each problem is added to errors with its full path.
    Returns the clean copy of the block: a new dict with only the keys of the schema
    (an optional number that is left out is None). Returns None when value is not a dict."""
    if not isinstance(value, dict):
        errors.append(f"{path}: must be a dict of values, got {shown(value)}")
        return None

    for key in value:
        if key not in schema:
            errors.append(f"{path}.{key}: unknown key. Allowed keys: {', '.join(schema)}")

    clean = {}
    for key, rule in schema.items():
        key_path = f"{path}.{key}"
        if not isinstance(rule, dict):
            # A mistake in the schema, not in the input
            raise TypeError(f"{key_path}: schema value must be a rule or a block, got {rule!r}")
        if key not in value:
            if is_rule(rule) and rule.get("optional"):
                clean[key] = None
            else:
                errors.append(f"{key_path}: missing")
        elif is_rule(rule):
            clean[key] = check_value(value[key], rule, key_path, errors)
        else:
            clean[key] = validate(value[key], rule, key_path, errors)
    return clean


def validate_at(data, path, schema, errors, *block_checks, path_prefix=""):
    """Check the block found at a dotted path of the input, for example
    'traffic_and_road_data.vehicle_data', then run its block_checks (only when all its
    fields are fine). Returns the clean copy, or None when there was a problem.
    path_prefix: where data itself sits in the whole input, for the error text. For example
    data = the traffic block, path = 'vehicle_data', path_prefix = 'traffic_and_road_data'."""
    errors_before = len(errors)
    value = data
    walked = [path_prefix] if path_prefix else []
    for key in path.split("."):
        if not isinstance(value, dict):
            errors.append(f"{'.'.join(walked) or 'input'}: must be a dict of values, got {shown(value)}")
            return None
        walked.append(key)
        if key not in value:
            errors.append(f"{'.'.join(walked)}: missing")
            return None
        value = value[key]

    path = ".".join(walked)
    clean = validate(value, schema, path, errors)
    if len(errors) == errors_before:
        for block_check in block_checks:
            for field, problem in block_check(clean):
                errors.append(f"{path}.{field}: {problem}" if field else f"{path}: {problem}")
    return clean if len(errors) == errors_before else None
