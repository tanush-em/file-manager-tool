import os
import sys
from pathlib import Path

import anthropic
from dotenv import load_dotenv

load_dotenv()

client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))
MODEL = "claude-3-5-haiku-20241022"

# ---------------------------------------------------------------------------
# Tool definitions (JSON schema passed to Claude)
# ---------------------------------------------------------------------------

TOOLS = [
    {
        "name": "list_files",
        "description": "List all files and folders in a directory.",
        "input_schema": {
            "type": "object",
            "properties": {
                "directory": {
                    "type": "string",
                    "description": "Absolute or relative path to the directory to list.",
                }
            },
            "required": ["directory"],
        },
    },
    {
        "name": "read_file",
        "description": "Read and return the text content of a file.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the file to read.",
                }
            },
            "required": ["path"],
        },
    },
    {
        "name": "search_files",
        "description": "Search for a keyword inside all text files within a directory (recursive).",
        "input_schema": {
            "type": "object",
            "properties": {
                "directory": {
                    "type": "string",
                    "description": "Directory to search within.",
                },
                "keyword": {
                    "type": "string",
                    "description": "Keyword or phrase to search for.",
                },
            },
            "required": ["directory", "keyword"],
        },
    },
    {
        "name": "write_file",
        "description": "Create or overwrite a file with the given content.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path of the file to write.",
                },
                "content": {
                    "type": "string",
                    "description": "Text content to write into the file.",
                },
            },
            "required": ["path", "content"],
        },
    },
    {
        "name": "delete_file",
        "description": "Delete a file. Will ask the user for confirmation before deleting.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path of the file to delete.",
                }
            },
            "required": ["path"],
        },
    },
    {
        "name": "rename_file",
        "description": "Rename or move a file from old_path to new_path.",
        "input_schema": {
            "type": "object",
            "properties": {
                "old_path": {
                    "type": "string",
                    "description": "Current path of the file.",
                },
                "new_path": {
                    "type": "string",
                    "description": "Destination path (new name or location).",
                },
            },
            "required": ["old_path", "new_path"],
        },
    },
]

# ---------------------------------------------------------------------------
# Tool implementations
# ---------------------------------------------------------------------------

def list_files(directory: str) -> str:
    try:
        p = Path(directory)
        if not p.exists():
            return f"Error: '{directory}' does not exist."
        if not p.is_dir():
            return f"Error: '{directory}' is not a directory."
        entries = sorted(p.iterdir(), key=lambda e: (e.is_file(), e.name))
        if not entries:
            return f"'{directory}' is empty."
        lines = []
        for entry in entries:
            tag = "[file]" if entry.is_file() else "[dir] "
            lines.append(f"  {tag} {entry.name}")
        return f"Contents of '{directory}':\n" + "\n".join(lines)
    except PermissionError:
        return f"Error: Permission denied reading '{directory}'."


def read_file(path: str) -> str:
    try:
        p = Path(path)
        if not p.exists():
            return f"Error: '{path}' does not exist."
        if not p.is_file():
            return f"Error: '{path}' is not a file."
        content = p.read_text(encoding="utf-8", errors="replace")
        if not content.strip():
            return f"'{path}' is empty."
        return f"--- {path} ---\n{content}"
    except PermissionError:
        return f"Error: Permission denied reading '{path}'."


def search_files(directory: str, keyword: str) -> str:
    try:
        p = Path(directory)
        if not p.exists():
            return f"Error: '{directory}' does not exist."
        matches = []
        for file in sorted(p.rglob("*")):
            if not file.is_file():
                continue
            try:
                text = file.read_text(encoding="utf-8", errors="replace")
                hits = [
                    f"  line {i+1}: {line.strip()}"
                    for i, line in enumerate(text.splitlines())
                    if keyword.lower() in line.lower()
                ]
                if hits:
                    matches.append(f"{file}:\n" + "\n".join(hits))
            except (PermissionError, OSError):
                continue
        if not matches:
            return f"No matches for '{keyword}' found in '{directory}'."
        return f"Search results for '{keyword}':\n\n" + "\n\n".join(matches)
    except PermissionError:
        return f"Error: Permission denied accessing '{directory}'."


def write_file(path: str, content: str) -> str:
    p = Path(path)
    action = "Overwriting" if p.exists() else "Creating"
    print(f"\n  [WARNING] {action} file: {p.resolve()}")
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return f"Successfully wrote {len(content)} characters to '{path}'."
    except PermissionError:
        return f"Error: Permission denied writing to '{path}'."
    except OSError as e:
        return f"Error: {e}"


def delete_file(path: str) -> str:
    p = Path(path)
    if not p.exists():
        return f"Error: '{path}' does not exist."
    if not p.is_file():
        return f"Error: '{path}' is not a file (will not delete directories)."
    print(f"\n  [WARNING] About to permanently delete: {p.resolve()}")
    try:
        answer = input("  Confirm deletion? [y/N]: ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        return "Deletion cancelled."
    if answer != "y":
        return f"Deletion of '{path}' cancelled by user."
    try:
        p.unlink()
        return f"'{path}' has been deleted."
    except PermissionError:
        return f"Error: Permission denied deleting '{path}'."
    except OSError as e:
        return f"Error: {e}"


def rename_file(old_path: str, new_path: str) -> str:
    try:
        src = Path(old_path)
        dst = Path(new_path)
        if not src.exists():
            return f"Error: '{old_path}' does not exist."
        dst.parent.mkdir(parents=True, exist_ok=True)
        src.rename(dst)
        return f"Renamed '{old_path}' → '{new_path}'."
    except PermissionError:
        return f"Error: Permission denied."
    except OSError as e:
        return f"Error: {e}"


# ---------------------------------------------------------------------------
# Tool dispatcher
# ---------------------------------------------------------------------------

TOOL_MAP = {
    "list_files": lambda i: list_files(i["directory"]),
    "read_file": lambda i: read_file(i["path"]),
    "search_files": lambda i: search_files(i["directory"], i["keyword"]),
    "write_file": lambda i: write_file(i["path"], i["content"]),
    "delete_file": lambda i: delete_file(i["path"]),
    "rename_file": lambda i: rename_file(i["old_path"], i["new_path"]),
}


def run_tool(name: str, inputs: dict) -> str:
    handler = TOOL_MAP.get(name)
    if handler is None:
        return f"Error: Unknown tool '{name}'."
    try:
        return handler(inputs)
    except Exception as e:
        return f"Error executing {name}: {e}"


# ---------------------------------------------------------------------------
# Chat loop
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = (
    "You are a helpful personal file manager assistant. "
    "Use the provided tools to help the user manage their filesystem. "
    "Always be concise. When a tool result is long, summarize the key points. "
    "Never guess file contents — use the tools."
)


def chat_loop():
    print("File Manager Bot  (type 'quit' or 'exit' to stop)\n")
    messages: list[dict] = []

    while True:
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            sys.exit(0)

        if not user_input:
            continue
        if user_input.lower() in {"quit", "exit"}:
            print("Goodbye.")
            break

        messages.append({"role": "user", "content": user_input})

        # Agentic loop: keep calling Claude until it stops requesting tools
        while True:
            response = client.messages.create(
                model=MODEL,
                max_tokens=4096,
                system=SYSTEM_PROMPT,
                tools=TOOLS,
                messages=messages,
            )

            # Append the full assistant turn to history
            messages.append({"role": "assistant", "content": response.content})

            if response.stop_reason == "end_turn":
                # Print the final text response
                for block in response.content:
                    if hasattr(block, "text"):
                        print(f"\nAssistant: {block.text}\n")
                break

            if response.stop_reason == "tool_use":
                tool_results = []

                for block in response.content:
                    if block.type != "tool_use":
                        continue

                    result = run_tool(block.name, block.input)

                    # Always show which tool ran and what it returned
                    print(f"\n  [TOOL] {block.name}({block.input})")
                    print(f"  [RESULT]\n{result}\n")

                    tool_results.append(
                        {
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": result,
                        }
                    )

                messages.append({"role": "user", "content": tool_results})
                # Loop back to call Claude again with the tool results
                continue

            # Unexpected stop reason
            print(f"[Unexpected stop_reason: {response.stop_reason}]")
            break


if __name__ == "__main__":
    chat_loop()
