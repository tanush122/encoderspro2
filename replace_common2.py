import re

file_path = r'e:\caiencoder\src\cai\tools\common.py'
with open(file_path, 'r', encoding='utf-8') as f:
    text = f.read()

# Replace those difficult raw strings with regex to capture # noqa
text = re.sub(
    r'print\(f"\\033\[32m\{context_msg\} \$ \{original_cmd_for_msg\}\\n\{output\}\\033\[0m"\)(.*?)$',
    r'sync_send_output(f"{context_msg} $ {original_cmd_for_msg}\\n{output}", OutputStyle.SUCCESS)\1',
    text, flags=re.MULTILINE
)

text = re.sub(
    r'print\(f"\\033\[33m\{context_msg\} \$ \{original_cmd_for_msg\}\\nTIMEOUT\\n\{error_output\}\\033\[0m"\)(.*?)$',
    r'sync_send_output(f"{context_msg} $ {original_cmd_for_msg}\\nTIMEOUT\\n{error_output}", OutputStyle.WARNING)\1',
    text, flags=re.MULTILINE
)

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(text)

print(f"Remaining prints: {text.count('print(') - text.count('cli_print')}")
