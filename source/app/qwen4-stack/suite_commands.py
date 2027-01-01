"""Shared v1 action names, validation and JSON results for CLI and MCP."""

import argparse
import json
import sys

from suite_handlers import handlers
import nvunlock_bridge
from suite_operations import PROTECTED, REQUIREMENTS

TYPES = {
    "string": (str,),
    "integer": (int,),
    "number": (float, int),
    "array": (list,),
    "object": (dict,),
    "boolean": (bool,),
}


def schema(action):
    original = action["input_schema"]
    # Some older pipeline entries use the shorthand "object" or "array".
    props = {
        k: {"type": v} if isinstance(v, str) else v
        for k, v in original.get("properties", {}).items()
    }
    return dict(original, properties=props)


def check_field(name, value, field):
    if type(value) not in TYPES[field["type"]]:
        raise ValueError(f"{name} must be {field['type']}")
    if "enum" in field and value not in field["enum"]:
        raise ValueError(f"Unsupported value for {name}")
    if "minLength" in field and len(value.strip()) < field["minLength"]:
        raise ValueError(f"{name} is too short")
    if "items" in field:
        for item in value:
            check_field(name, item, field["items"])


def validate(action, args):
    if not isinstance(args, dict):
        raise ValueError("Expected a JSON object")
    spec = schema(action)
    explicit = action.get("confirmation", "").startswith("explicit_confirmation")
    if (explicit or "confirm" in spec.get("required", [])) and args.get(
        "confirm"
    ) is not True:
        raise PermissionError("Explicit boolean confirm=true required")
    if args.keys() - spec.get("properties", {}).keys():
        raise ValueError("Unexpected action parameter")
    for key in spec.get("required", []):
        if key not in args:
            raise ValueError(f"Missing field: {key}")
    for name, field in spec["properties"].items():
        if name in args:
            check_field(name, args[name], field)


class Commands:
    def __init__(self, service, cpu=None):
        self.service = service
        self.cpu = cpu
        self.core = service.load_core()
        self.actions = {}
        self.aliases = {}
        tools = {t["name"] for t in service.TOOLS}
        for action in service.load_actions()["actions"]:
            interfaces = action["interfaces"]
            name = interfaces["mcp"]
            if name not in tools:
                continue
            key = action["id"]
            self.actions[key] = action
            for alias in [key, name] + interfaces["cli"].split()[1:2]:
                if self.aliases.setdefault(alias, key) != key:
                    raise ValueError(f"Ambiguous action: {alias}")

    def contract(self):
        api = handlers(self.core, "api")
        return {
            **self.core.shared_status(),
            "contract_version": "1.0",
            "application": "ai-suite",
            "statuses": {"ok": 0, "error": 2, "blocked": 3},
            "actions": [
                dict(
                    id=key,
                    input_schema=schema(a),
                    confirmation=a["confirmation"],
                    safety=a["safety"],
                    gpu_lock=a["gpu_lock"],
                    prerequisites=(
                        ["CPU archive"]
                        if self.cpu and key == "archive.search"
                        else REQUIREMENTS.get(key, [])
                    ),
                    availability=(
                        "unavailable_cpu"
                        if self.cpu and (key in PROTECTED or key == "comfy.free")
                        else "portable"
                        if self.cpu and key in ("chat.ask", "archive.search")
                        else self.service.availability(a["interfaces"]["mcp"])
                    ),
                    cli=key,
                    mcp=key,
                    legacy_mcp=a["interfaces"]["mcp"],
                    http=f"POST /actions/{key}" if key in api else None,
                )
                for key, a in self.actions.items()
            ],
        }

    def tools(self, legacy=False):
        return [
            {
                "name": a["interfaces"]["mcp"] if legacy else a["id"],
                "description": a.get("title", a["id"])
                + " · "
                + a["id"]
                + " · "
                + a["confirmation"],
                "inputSchema": schema(a),
            }
            for a in self.actions.values()
        ] + ([] if self.cpu else nvunlock_bridge.MCP.tools())

    def execute(self, name, args, interface):
        key = self.aliases.get(name, name)
        core = self.core
        try:
            if key.startswith(nvunlock_bridge.PREFIX):
                if self.cpu or interface not in ("mcp", "cli"):
                    raise PermissionError("Unavailable in this interface")
                tool = key.removeprefix(nvunlock_bridge.PREFIX)
                if interface == "cli" and tool == "studio_pair":
                    raise ValueError("Use Jarvis or --mcp for persistent pairing")
                value = nvunlock_bridge.MCP.call(
                    tool, args, locked=self.service.gpu_lock().get("active", True))
                return core.result_envelope(key, value, interface=interface)
            if key not in self.actions:
                raise ValueError("Unknown or unavailable action")
            action = self.actions[key]
            if interface not in {"cli", "mcp", "ui", "api"}:
                raise PermissionError("Content is not a control interface")
            validate(action, args)
            common = handlers(core, interface)
            if self.cpu and (key in PROTECTED or key == "comfy.free"):
                raise PermissionError("Unavailable in CPU profile")
            if key in common and not (
                self.cpu and key in ("archive.search", "chat.ask")
            ):
                value = common[key](args)
            elif self.cpu and key in ("chat.ask", "archive.search"):
                import suite_cpu

                if key == "chat.ask":
                    msgs = [dict(role="user", content=args["prompt"])]
                    value = suite_cpu.answer(
                        self.cpu, suite_cpu.CHATS[0], msgs, 0, False
                    )[0]
                else:
                    core.require_gpu_unlocked(key)
                    value = suite_cpu.lookup(self.cpu, args["query"])[0]
            elif self.cpu:
                raise PermissionError("Unavailable in CPU profile")
            else:
                value = self.service.call(
                    action["interfaces"]["mcp"], args, interface=interface
                )
            response = core.result_envelope(key, value, interface=interface)
        except Exception as exc:
            response = core.result_envelope(key, error=exc, interface=interface)
        if key in self.actions:
            core.audit_action(key, response["status"], interface)
        return response

    def serve(self, legacy=False):
        for stream in (sys.stdin, sys.stdout):
            if hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8")
        for line in sys.stdin:
            if not line.strip():
                continue
            ident = None
            try:
                message = json.loads(line)
                if not isinstance(message, dict) or not isinstance(
                    message.get("method"), str
                ):
                    raise ValueError("Expected JSON-RPC method")
                if "id" not in message:
                    continue
                ident = message["id"]
                method = message["method"]
                if method == "initialize":
                    result = {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {"tools": {}},
                        "serverInfo": {
                            "name": "ai-suite",
                            "version": self.core.SUITE_VERSION,
                        },
                    }
                elif method == "ping":
                    result = {}
                elif method == "tools/list":
                    result = {"tools": self.tools(legacy)}
                elif method == "tools/call":
                    params = message["params"]
                    if not isinstance(params, dict) or not isinstance(
                        params.get("name"), str
                    ):
                        raise ValueError("Missing tool name")
                    envelope = self.execute(
                        params["name"], params.get("arguments", {}), "mcp"
                    )
                    result = {
                        "content": [
                            {
                                "type": "text",
                                "text": json.dumps(envelope, ensure_ascii=False),
                            }
                        ],
                        "isError": not envelope["ok"],
                    }
                else:
                    raise NotImplementedError()
                reply = {"result": result}
            except json.JSONDecodeError:
                reply = {"error": {"code": -32700, "message": "Parse error"}}
            except (KeyError, ValueError, TypeError):
                reply = {"error": {"code": -32602, "message": "Invalid parameters"}}
            except NotImplementedError:
                reply = {"error": {"code": -32601, "message": "Unknown method"}}
            print(json.dumps(dict(reply, jsonrpc="2.0", id=ident)), flush=True)


def parameters(options, action):
    values = json.loads(options.json) if options.json is not None else {}
    if not isinstance(values, dict):
        raise ValueError("--json requires an object")
    if options.text is not None:
        if options.json is not None:
            raise ValueError("Choose --text or --json")
        text = options.text
        template = action["interfaces"]["cli"]
        if "--text" not in template:
            raise ValueError("Use --json for this action")
        if "<json>" in template:
            payload = json.loads(text)
            values = (
                {"changes": payload} if action["id"] == "settings.update" else payload
            )
        elif "<subject>" in template:
            values = {"prompt_spec": {"subject": text}}
        elif "<toggle csv>" in template:
            values = {"enabled": text.split(",")}
        elif "<program:action>" in template or "omp:lu" in template:
            first, second = text.split(":", 1)
            names = (
                ("program", "action")
                if "<program:action>" in template
                else ("previous_mode", "failed_mode")
            )
            values = dict(zip(names, (first, second), strict=False))
        else:
            fields = schema(action)["properties"]
            field = next(k for k in ("prompt", "category", *fields) if k in fields)
            values[field] = text
    if not isinstance(values, dict):
        raise ValueError("Expected an object")
    for name in ("tags", "characters"):
        raw = getattr(options, name)
        if raw is not None:
            values[name] = [v.strip() for v in raw.split(",") if v.strip()]
    if options.confirm:
        if "confirm" in values and values["confirm"] is not True:
            raise ValueError("Contradictory confirmation")
        values["confirm"] = True
    return values


def main(service, cpu=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(
        description="AI Suite · actions.list | actions.describe --json ... | --mcp"
    )
    parser.add_argument("action", nargs="?")
    parser.add_argument("--cli")
    parser.add_argument("--json")
    parser.add_argument("--text")
    parser.add_argument("--tags")
    parser.add_argument("--characters")
    parser.add_argument("--confirm", action="store_true")
    parser.add_argument("--mcp", action="store_true")
    parser.add_argument(
        "--contract", action="store_true", help="Export the shared JSON contract"
    )
    options = parser.parse_args()
    if options.cli and options.action:
        parser.error("Choose an action ID or --cli, not both")
    if options.mcp and (options.cli or options.action or options.contract):
        parser.error("--mcp expects requests on stdin")
    commands = Commands(service, cpu)
    if options.contract:
        print(json.dumps(commands.contract(), ensure_ascii=False, indent=2))
        return 0
    if options.mcp:
        commands.serve()
        return 0
    name = options.action or options.cli or "actions.list"
    key = commands.aliases.get(name, name)
    try:
        args = (
            parameters(options, commands.actions[key])
            if key in commands.actions
            else json.loads(options.json or "{}") if key.startswith(nvunlock_bridge.PREFIX) else {}
        )
        response = commands.execute(key, args, "cli")
    except (ValueError, TypeError) as exc:
        response = service.load_core().result_envelope(key, error=exc, interface="cli")
    print(json.dumps(response, ensure_ascii=False))
    return {"ok": 0, "blocked": 3}.get(response["status"], 2)
