#!/usr/bin/env python3
import os, re, sys, json, subprocess, threading

# We’ll forward all args after this script to the real server (uvx mcp-gsuite …)
REAL_CMD = ["uvx"] + sys.argv[1:]

HEADER_RE = re.compile(rb"Content-Length:\s*(\d+)\r\n\r\n", re.IGNORECASE)

def sanitize_schema(msg):
    # Patch ListTools responses: move/remove illegal property-level `required`
    try:
        if not isinstance(msg, dict):
            return msg
        result = msg.get("result")
        if not isinstance(result, dict):
            return msg
        tools = result.get("tools")
        if not isinstance(tools, list):
            return msg
        for t in tools:
            # Different MCP impls use different keys; try a few
            schema = t.get("inputSchema") or t.get("schema") or t.get("parameters")
            if isinstance(schema, dict):
                _fix_schema(schema)
    except Exception:
        pass
    return msg

def _fix_schema(schema):
    # Only care about object schemas; recurse for nested structures
    if not isinstance(schema, dict):
        return
    if schema.get("type") == "object":
        props = schema.get("properties")
        if isinstance(props, dict):
            top_required = set(schema.get("required", []))
            for name, prop in list(props.items()):
                if isinstance(prop, dict) and "required" in prop:
                    val = prop.pop("required", None)
                    # If someone put `required: true` at property-level, move it up
                    if isinstance(val, bool) and val:
                        top_required.add(name)
                    # If `required: false`, just delete it (invalid in JSON Schema)
            if top_required:
                schema["required"] = sorted(top_required)
    # Recurse
    for v in list(schema.values()):
        if isinstance(v, dict):
            _fix_schema(v)
        elif isinstance(v, list):
            for item in v:
                if isinstance(item, dict):
                    _fix_schema(item)

def pump(src, dst, patch=False):
    buf = b""
    while True:
        chunk = src.read(1)
        if not chunk:
            break
        buf += chunk
        while True:
            m = HEADER_RE.search(buf)
            if not m:
                break
            length = int(m.group(1))
            start = m.end()
            if len(buf) - start < length:
                break
            body = buf[start:start+length]
            rest = buf[start+length:]
            if patch:
                try:
                    msg = json.loads(body.decode("utf-8"))
                    msg = sanitize_schema(msg)
                    body = json.dumps(msg).encode("utf-8")
                except Exception:
                    pass
            out = b"Content-Length: " + str(len(body)).encode() + b"\r\n\r\n" + body
            dst.write(out); dst.flush()
            buf = rest

def main():
    child = subprocess.Popen(
        REAL_CMD,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=None,  # let the child’s stderr inherit the parent’s stderr
    )
    t_in = threading.Thread(target=pump, args=(sys.stdin.buffer, child.stdin, False), daemon=True)
    t_out = threading.Thread(target=pump, args=(child.stdout, sys.stdout.buffer, True), daemon=True)
    t_in.start(); t_out.start()
    child.wait()

if __name__ == "__main__":
    main()
