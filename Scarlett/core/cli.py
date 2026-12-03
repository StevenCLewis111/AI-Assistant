"""cli.py: the assistant in a terminal window (python main.py --cli). Handy for testing and debugging."""
import config as C, assistant, commands, local_ai

def ask_yes_no(question):
    return input(f"\n{question}\nAllow? [y/N] ").strip().lower() in ("y", "yes")

def run():
    name = C.get("assistant_name", "Scarlett")
    print(f"{name} is ready. Type /help for commands, /quit to leave.\n")
    if C.get("brain.engine") == "ollama":
        try: print("  " + local_ai.ensure(on_status=lambda t: print("  " + t)))
        except Exception as e: print(f"  The brain didn't start: {e}")
    while True:
        try: text = input("you > ").strip()
        except (EOFError, KeyboardInterrupt): print(); break
        if not text: continue
        reply = commands.handle(text)
        if reply is commands.QUIT: break
        if reply is not None: print(reply + "\n"); continue
        print(f"{name.lower()} > ", end="", flush=True)
        for kind, value in assistant.respond(text, confirm=ask_yes_no):
            if kind == "text": print(value, end="", flush=True)
            elif kind == "tool": print(f"\n  [using {value['name']}]", flush=True)
            elif kind == "error": print(f"\n  Problem: {value}")
        print("\n")
