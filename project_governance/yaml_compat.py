"""Small YAML compatibility layer.

PyYAML is used when installed. The fallback intentionally supports the small,
documented YAML subset used by governance manifests, policies and secret
indexes so the core CLI still works with the Python standard library alone.
"""
import ast
import json
import re


class YAMLError(ValueError):
    """Raised when a supported YAML document cannot be parsed safely."""


def safe_load(text):
    try:
        import yaml  # optional extension dependency
    except ImportError:
        return minimal_safe_load(text)
    try:
        return yaml.safe_load(text)
    except Exception as exc:
        raise YAMLError(str(exc)) from exc


def _strip_comment(value):
    quote = None
    for index, char in enumerate(value):
        if char in "'\"":
            quote = None if quote == char else char if quote is None else quote
        elif char == "#" and quote is None and (index == 0 or value[index - 1].isspace()):
            return value[:index].rstrip()
    return value.rstrip()


def _split_inline(value):
    parts = []
    start = 0
    quote = None
    for index, char in enumerate(value):
        if char in "'\"":
            quote = None if quote == char else char if quote is None else quote
        elif char == "," and quote is None:
            parts.append(value[start:index].strip())
            start = index + 1
    parts.append(value[start:].strip())
    return parts


def _scalar(value, line_no):
    value = _strip_comment(value).strip()
    if not value:
        return None
    if value.startswith("["):
        if not value.endswith("]"):
            raise YAMLError(f"line {line_no}: unterminated list")
        inner = value[1:-1].strip()
        return [] if not inner else [_scalar(item, line_no) for item in _split_inline(inner)]
    if value.startswith(("{", "(")):
        try:
            return ast.literal_eval(value)
        except (SyntaxError, ValueError) as exc:
            raise YAMLError(f"line {line_no}: invalid inline value") from exc
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
        if value[0] == '"':
            try:
                return json.loads(value)
            except json.JSONDecodeError as exc:
                raise YAMLError(f"line {line_no}: invalid quoted string") from exc
        return value[1:-1].replace("''", "'")
    lowered = value.lower()
    if lowered in {"true", "yes", "on"}:
        return True
    if lowered in {"false", "no", "off"}:
        return False
    if lowered in {"null", "none", "~"}:
        return None
    if re.fullmatch(r"[-+]?\d+", value):
        return int(value)
    if re.fullmatch(r"[-+]?(?:\d+\.\d*|\.\d+)", value):
        return float(value)
    return value


def minimal_safe_load(text):
    lines = []
    for line_no, raw in enumerate(text.splitlines(), 1):
        if "\t" in raw[: len(raw) - len(raw.lstrip())]:
            raise YAMLError(f"line {line_no}: tabs are not supported for indentation")
        content = _strip_comment(raw).strip()
        if not content:
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        lines.append((indent, content, line_no))
    if not lines:
        return None

    def split_key(content, line_no):
        if content.startswith("-"):
            return None
        match = re.match(r"([^:]+):(.*)$", content)
        if not match or not match.group(1).strip():
            raise YAMLError(f"line {line_no}: expected key: value")
        return match.group(1).strip(), match.group(2).strip()

    def parse_block(index, indent):
        if index >= len(lines) or lines[index][0] != indent:
            raise YAMLError("invalid indentation")
        is_list = lines[index][1].startswith("-")
        result = [] if is_list else {}
        while index < len(lines) and lines[index][0] == indent:
            _, content, line_no = lines[index]
            if is_list:
                if not content.startswith("-"):
                    raise YAMLError(f"line {line_no}: mixed mapping and list")
                item = content[1:].strip()
                index += 1
                if not item:
                    if index < len(lines) and lines[index][0] > indent:
                        value, index = parse_block(index, lines[index][0])
                    else:
                        value = None
                elif ":" in item:
                    key, raw_value = split_key(item, line_no)
                    value = {key: _scalar(raw_value, line_no)} if raw_value else {key: None}
                    if index < len(lines) and lines[index][0] > indent:
                        child, index = parse_block(index, lines[index][0])
                        if not isinstance(child, dict):
                            raise YAMLError(f"line {line_no}: mapping item has non-mapping child")
                        value.update(child)
                else:
                    value = _scalar(item, line_no)
                    if index < len(lines) and lines[index][0] > indent:
                        raise YAMLError(f"line {line_no}: scalar item cannot have a child")
                result.append(value)
            else:
                if content.startswith("-"):
                    raise YAMLError(f"line {line_no}: mixed list and mapping")
                key, raw_value = split_key(content, line_no)
                index += 1
                if raw_value:
                    value = _scalar(raw_value, line_no)
                elif index < len(lines) and lines[index][0] > indent:
                    value, index = parse_block(index, lines[index][0])
                else:
                    value = None
                result[key] = value
        return result, index

    value, index = parse_block(0, lines[0][0])
    if index != len(lines):
        raise YAMLError("invalid trailing indentation")
    return value
