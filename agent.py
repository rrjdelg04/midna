import re
from llm import ask
from mailbox_io import init_mailbox, read_context, post_update

def strip_thinking(text: str) -> str:
    return re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()

init_mailbox()
shared_context = read_context()

prompt = f"""#Context#
{shared_context}

#Objective#
Answer the user's question concisely using only the provided context.

#User Question#
What is my current setup and goal?"""

print("Asking local qwen3:4b with shared context...\n")
raw_reply = ask(prompt, model="local-backup")
reply = strip_thinking(raw_reply)
print("Local Reply:\n", reply)

post_update("qwen3:4b", f"Confirmed context: {reply}")
print("\nSaved update to mailbox/handoff.md")