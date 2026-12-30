import json
import re

RULES = "Read [Codex execution rules](../../CODEX.md) once per session before using this skill."
COMMAND = re.compile(
    r"(^description: \"|^\s*(?:[-*>#]+\s+)?|[`\[]|[.,]\s+|"
    r"\b(?:ask|for|invoke|like|run|try|type|use|with|then|or|and)\s+)"
    r"/(?:pstack:)?([a-z0-9-]+)(?=$|[\s`'\")\]]|[.,;:!?](?=$|[\s`'\")\]]))",
    re.I,
)


def _commands(text, skills):
    def replace(match):
        return match[1] + "$pstack:" + match[2] if match[2] in skills else match[0]

    fence = None
    lines = text.splitlines(keepends=True)
    for i, line in enumerate(lines):
        if fence:
            if line.strip().startswith(fence[1]) and not line.strip().strip(fence[1][0]):
                fence = None
        elif opening := re.match(r"\s*(`{3,}|~{3,})(.*)", line):
            fence = opening
        if (not fence or fence[2].strip() in {"text", "prompt", "md", "markdown"}) and not line.startswith(("    ", "\t")):
            parts = re.split(r"(`[^`]+`)", line)
            for j, part in enumerate(parts):
                if j % 2 == 0 or re.match(r"`(?:/|(?:use|ask|run|try|invoke|type)\s+)", part, re.I):
                    prefix = "@" if j and j % 2 == 0 else ""
                    parts[j] = COMMAND.sub(replace, prefix + part)[len(prefix):]
            lines[i] = "".join(parts)
    return "".join(lines)


def _adapt_skill_frontmatter(path: str, name: str, text: str) -> str:
    error = ValueError(f"{path}: unsupported skill frontmatter")
    header = re.match(r"---(\r?\n)(.*?)^---(?:\r?\n|$)", text, re.M | re.S)
    if not header:
        raise error
    newline, metadata = header.groups()
    fields = {}
    key = None
    folded = []
    for line in metadata.splitlines():
        if line.startswith("  ") and key == "description" and fields[key] == ">-":
            folded.append(line.strip())
            continue
        key, sep, value = line.partition(": ")
        if not sep or key in fields or key not in {
            "name", "description", "disable-model-invocation", "icon", "color", "paths"
        }:
            raise error
        fields[key] = value.strip()
    if fields.get("name") != name or fields.get("disable-model-invocation", "true") not in {"true", "false"}:
        raise error
    description = fields.get("description", "")
    if description == ">-":
        description = " ".join(folded)
    elif description.startswith('"'):
        try:
            description = json.loads(description)
        except ValueError as exc:
            raise error from exc
    elif description.startswith((">", "|", "[", "{", "'", "#", "&", "*", "!")):
        raise error
    if not description.strip():
        raise error

    body = text[header.end():].lstrip("\r\n")
    if not name.startswith("principle-") and not body.startswith(RULES):
        body = RULES + newline * 2 + body
    return newline.join(["---", "name: " + name, "description: " + json.dumps(description, ensure_ascii=False),
                         "---", "", body])


def adapt(path: str, data: bytes, skills: set[str]) -> bytes:
    if not path.endswith(".md") or not path.startswith(("skills/", "agents/")):
        return data
    text = data.decode().replace(".cursor/skills/", ".agents/skills/")
    entry = re.fullmatch(r"skills/([^/]+)/SKILL\.md", path)
    if entry:
        text = _adapt_skill_frontmatter(path, entry[1], text)

    return _commands(text, skills).encode()
