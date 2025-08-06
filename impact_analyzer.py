import os
import subprocess
import requests
from pathlib import Path
from dotenv import load_dotenv

# === 1. LOAD CLAUDE API KEY ===
load_dotenv()
CLAUDE_API_KEY = os.getenv("ANTHROPIC_API_KEY")

# === 2. CONFIGURATION ===
REPO_PATH = "demo-impact-analyzer-repo"   # Adjust if needed
DIFF_REF = "main"            # Base branch or commit
CLAUDE_MODEL = "claude-opus-4-20250514"
MAX_TOKENS = 1000


# === 3. GIT DIFF ===
def get_git_diff(repo_path, ref="main"):
    print("🔍 Getting git diff...")
    os.chdir(repo_path)
    result = subprocess.run(["git", "diff", ref], capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"Git diff failed: {result.stderr}")
    return result.stdout


# === 4. FILE LOADING ===
def get_all_code_files(repo_path, extensions=(".py",)):
    print("📂 Scanning files...")
    files = []
    for path in Path(repo_path).rglob("*"):
        if path.suffix in extensions and path.is_file():
            files.append(path)
    return files

def read_files_as_dict(files):
    contents = {}
    for f in files:
        try:
            with open(f, "r", encoding="utf-8") as file:
                contents[str(f)] = file.read()
        except Exception as e:
            print(f"⚠️ Failed to read {f}: {e}")
    return contents


# === 5. PROMPT BUILDER ===
def build_prompt(diff, files_content):
    prompt = "Here is a git diff of the latest changes:\n"
    prompt += f"\n```diff\n{diff}\n```\n"

    prompt += "\nHere is the current state of relevant files:\n"
    for file_path, content in files_content.items():
        prompt += f"\n=== FILE: {file_path} ===\n```python\n{content}\n```\n"

    prompt += (
        "\n\nPlease answer:\n"
        "1. What modules/functions are directly impacted?\n"
        "2. What downstream modules or tests may break?\n"
        "3. What additional files should be reviewed?\n"
    )
    return prompt


# === 6. CALL CLAUDE ===
def call_claude(prompt):
    print("🤖 Calling Claude API...")
    headers = {
        "x-api-key": CLAUDE_API_KEY,
        "anthropic-version": "2023-06-01",
        "Content-Type": "application/json"
    }

    # body = {
    #     "model": CLAUDE_MODEL,
    #     "max_tokens": MAX_TOKENS,
    #     "messages": [
    #         {
    #             "role": "system",
    #             "content": (
    #                 "You are a senior software architect specializing in code impact analysis.\n"
    #                 "Given a Git diff and source code, identify what is directly and indirectly affected.\n"
    #                 "Analyze layered architectures (e.g., API → Service → DAL) and suggest test updates."
    #             )
    #         },
    #         {
    #             "role": "user",
    #             "content": prompt
    #         }
    #     ]
    # }

    body = {
    "model": CLAUDE_MODEL,
    "max_tokens": MAX_TOKENS,
    "system": (
        "You are a senior software architect skilled in static analysis and layered architecture reasoning. "
        "Analyze diffs, dependency flows, and suggest tests or file risks accordingly."
    ),
    "messages": [
        {
            "role": "user",
            "content": prompt
        }
    ]
}

    response = requests.post("https://api.anthropic.com/v1/messages", headers=headers, json=body)

    if response.status_code != 200:
        raise RuntimeError(f"Claude API call failed: {response.text}")
    
    return response.json()["content"][0]["text"]


# === 7. MAIN ===
def main():
    diff = get_git_diff(REPO_PATH, DIFF_REF)
    files = get_all_code_files(REPO_PATH)
    file_contents = read_files_as_dict(files)
    prompt = build_prompt(diff, file_contents)
    output = call_claude(prompt)

    print("\n🧠 Claude's Impact Analysis:\n")
    print(output)


if __name__ == "__main__":
    main()
