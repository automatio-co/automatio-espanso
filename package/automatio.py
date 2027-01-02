"""Automatio for Espanso. Espanso runs this file and types what it prints.

    automatio.py search   words from the form (ESPANSO_WEB_QUERY)
    automatio.py read     address from the form (ESPANSO_WEB_URL)
    automatio.py ask      question from the form (ESPANSO_WEB_QUESTION)
    automatio.py answer   answer of the last question
    automatio.py key      saves the key from the form (ESPANSO_WEB_KEY)

It talks to automatio.ai only, never follows a redirect, and writes two small files in your
own settings folder: the API key and the number of the last question. Python 3, no packages.
"""

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
import uuid

API = "https://automatio.ai/api/v1"
# Espanso does nothing else while a command runs, so a command ends after this time
END = time.monotonic() + 45


# An agent can begin with a remark about its work. This line separates that from the answer
LINE = re.compile(r"^[ \t*`]*={3,}[ \t]*TEXT[ \t]*={3,}[ \t*`]*\r?$", re.M | re.I)


class Problem(Exception):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_):
        return None


def folder():
    base = os.environ.get("APPDATA") if os.name == "nt" else os.environ.get("XDG_CONFIG_HOME")
    return os.path.join(base or os.path.join(os.path.expanduser("~"), ".config"), "automatio-espanso")


def load(name):
    try:
        with open(os.path.join(folder(), name), encoding="utf-8") as file:
            return file.read().strip()
    except OSError:
        return ""


def save(name, text):
    os.makedirs(folder(), mode=0o700, exist_ok=True)
    path = os.path.join(folder(), name)
    with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as file:
        file.write(text)


def field(name):
    value = os.environ.get("ESPANSO_WEB_" + name, "").strip()
    if not value:
        raise Problem("nothing was typed in the form.")
    return value


def call(method, route, body=None, key=None):
    key = key or load("api-key")
    if not key:
        raise Problem("save your API key first. Type :webkey in a text field.")
    request = urllib.request.Request(API + route, method=method, headers={"Authorization": "Bearer " + key, "User-Agent": "automatio-espanso/0.1.2"})
    if body is not None:
        request.data = json.dumps(body).encode()
        request.add_header("Content-Type", "application/json")
    try:
        with urllib.request.build_opener(NoRedirect).open(request, timeout=max(1, END - time.monotonic())) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        try:
            answer = json.load(error)
        except ValueError:
            answer = {}
        remedy = answer.get("remedy") or {}
        raise Problem(" ".join(filter(None, [answer.get("error") or f"the service answered {error.code}.", remedy.get("action")])))
    except (OSError, ValueError):
        raise Problem("could not reach automatio.ai.")


def search():
    found = call("POST", "/tools/web_search", {"query": field("QUERY")})["data"]["results"][:5]
    return "\n".join(f"- {page['title']}: {page['url']}" for page in found) or "Nothing found."


def read():
    url = field("URL")
    if "://" not in url:
        url = "https://" + url
    return call("POST", "/tools/web_read_url", {"url": url})["data"]["content"]


def text_only(answer):
    """The answer without a remark before it. An answer without the line counts as a whole."""
    before, *after = LINE.split(answer, maxsplit=1)
    return "".join(after).strip() or before.strip()


def ask():
    goal = field("QUESTION") + (
        "\n\nYour answer is typed into a text field while a person writes. Plain text, no Markdown, "
        "only the answer, as short as the question allows, then the address of the main source. "
        "Write a line that holds only === TEXT === directly before the answer: what stands above it is not typed."
    )
    body = {"goal": goal, "idempotencyKey": "espanso-" + uuid.uuid4().hex}
    save("last-question", call("POST", "/agent", body)["jobId"])
    return answer(wait=True)


def answer(wait=False):
    job = load("last-question")
    if not job:
        raise Problem("there is no question yet. Type :webask first.")
    while True:
        task = call("GET", "/agent/" + job)
        status = task["status"]
        if status == "completed":
            if task.get("resultWithheld"):
                raise Problem("the answer uses private data. Read it in your chats at automatio.ai.")
            return text_only(task.get("result") or "") + (" (not finished)" if task.get("stoppedEarly") else "")
        if status == "awaiting_input":
            raise Problem("the agent has a question for you. Answer it in your chats at automatio.ai.")
        if status != "running":
            raise Problem(f"the task {status}.")
        if not wait or END - time.monotonic() < 8:
            return "[Automatio is still working on it. Type :webanswer for the answer.]"
        time.sleep(3)


def key():
    value = field("KEY")
    call("GET", "/me", key=value)
    save("api-key", value)
    return "Automatio: the key is saved."


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        print({"search": search, "read": read, "ask": ask, "answer": answer, "key": key}[sys.argv[1]]())
    except Problem as problem:
        print(f"[Automatio: {problem}]")
