"""Static interface inventory. A registry label alone does not verify a UI binding."""

import ast
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent


def cli_choices(path):
    tree = ast.parse(path.read_bytes())
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and getattr(node.func, "attr", "") == "add_argument"
        ):
            if node.args and getattr(node.args[0], "value", None) == "--cli":
                return set(
                    ast.literal_eval(
                        next(k.value for k in node.keywords if k.arg == "choices")
                    )
                )
    return set()


def main():
    actions = json.loads((BASE / "suite-actions.json").read_bytes())["actions"]
    paths = json.loads((BASE / "suite-openapi.json").read_bytes())["paths"]
    import sys

    sys.path.insert(0, str(BASE.parent))
    from suite_commands import schema
    from suite_handlers import handlers
    from suite_operations import REQUIREMENTS

    from suite import Commands, service

    commands = Commands(service())
    cli = commands.aliases
    contract = commands.contract()
    availability = {r["id"]: r["availability"] for r in contract["actions"]}
    old = cli_choices(BASE.parent / "AI-Suite-Original-7861.py")
    registered = set(handlers(commands.core, "api"))
    names = {tool["name"] for tool in commands.tools()}
    dispatch = ast.parse((BASE / "suite-mcp.py").read_bytes())
    call = next(
        n for n in dispatch.body if isinstance(n, ast.FunctionDef) and n.name == "call"
    )
    direct = {
        n.comparators[0].value
        for n in ast.walk(call)
        if isinstance(n, ast.Compare)
        and getattr(n.left, "id", "") == "name"
        and isinstance(n.ops[0], ast.Eq)
        and isinstance(n.comparators[0], ast.Constant)
    }
    rows, gaps = [], []
    for action in actions:
        i = action["interfaces"]
        key = action["id"]
        command = i.get("cli", "").split()
        option = command[1] if len(command) > 1 and command[0] == "--cli" else None
        bound = key in registered or i["mcp"] in direct
        row = dict(
            id=key,
            cli=bound and cli.get(option) == key and cli.get(key) == key,
            legacy_cli=option in old,
            mcp=bound and key in names and cli.get(i.get("mcp")) == key,
            api=key in registered,
            openapi="post" in paths.get("/actions/" + key, {}),
            ui_label=i.get("ui"),
        )
        post = paths.get("/actions/" + key, {}).get("post", {})
        expected = schema(action)
        actual = (
            post.get("requestBody", {})
            .get("content", {})
            .get("application/json", {})
            .get("schema")
        )
        row.update(
            aliases=[option, i["mcp"]],
            confirmation=action["confirmation"],
            safety=action["safety"],
            gpu_lock=action["gpu_lock"],
            parameters=expected,
            prerequisites=REQUIREMENTS.get(key, []),
            gui_binding="unverified" if i.get("ui") else "unsupported",
            error_statuses=contract["statuses"],
            availability=availability.get(key, "unsupported"),
            cancel="separate action" if key.endswith(".cancel") else "unverified",
            http_handler="registered" if key in registered else "unsupported",
        )
        if actual != expected or post.get("security") != [{"localBearer": []}]:
            gaps.append({"id": key, "interface": "openapi-contract"})
        rows.append(row)
        for field in ("cli", "mcp", "api", "openapi", "ui_label"):
            if not row[field] and i.get(field) not in ("planned", "unverified"):
                gaps.append({"id": key, "interface": field})
    counts = {
        k: sum(bool(r[k]) for r in rows)
        for k in ("cli", "legacy_cli", "mcp", "api", "openapi")
    }
    print(
        json.dumps(
            dict(ok=not gaps, actions=len(rows), counts=counts, gaps=gaps, rows=rows),
            indent=2,
        )
    )
    if gaps:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
