import re

file_path = r'e:\caiencoder\src\cai\tools\common.py'
with open(file_path, 'r', encoding='utf-8') as f:
    text = f.read()

# 1. Add import
if 'from cai.core.io_provider import' not in text:
    text = text.replace('from cai.util import format_time', 
                        'from cai.core.io_provider import sync_send_output, OutputStyle\nfrom cai.util import format_time')

# 2. Replacements
replacements = [
    (
        'print(color(f"Invalid CAI_WORKSPACE name \'{workspace_name}\'. "\\n                        f"Using directory \'{base_dir}\' instead.", fg="yellow"))',
        'sync_send_output(f"Invalid CAI_WORKSPACE name \'{workspace_name}\'. Using directory \'{base_dir}\' instead.", OutputStyle.WARNING)'
    ),
    (
        'print(color(f"Error creating/accessing host workspace directory \'{abs_target_dir}\': {e}",\\n                    fg="red"))',
        'sync_send_output(f"Error creating/accessing host workspace directory \'{abs_target_dir}\': {e}", OutputStyle.ERROR)'
    ),
    (
        'print(color(f"Falling back to current directory: {os.getcwd()}", fg="yellow"))',
        'sync_send_output(f"Falling back to current directory: {os.getcwd()}", OutputStyle.WARNING)'
    ),
    (
        'print(color(f"Invalid CAI_WORKSPACE name \'{workspace_name}\' for container. "\\n                        f"Using \'/workspace\'.", fg="yellow"))',
        'sync_send_output(f"Invalid CAI_WORKSPACE name \'{workspace_name}\' for container. Using \'/workspace\'.", OutputStyle.WARNING)'
    ),
    (
        'print(color(f"Session {session_id_short} did not terminate gracefully, sending SIGKILL...", fg="yellow"))',
        'sync_send_output(f"Session {session_id_short} did not terminate gracefully, sending SIGKILL...", OutputStyle.WARNING)'
    ),
    (
        'print(color(f"Session {session_id_short} process {self.process.pid} may still be running after termination attempts.", fg="red"))',
        'sync_send_output(f"Session {session_id_short} process {self.process.pid} may still be running after termination attempts.", OutputStyle.ERROR)'
    ),
    (
        'print(color(f"Failed to start session: {error_msg}", fg="red"))',
        'sync_send_output(f"Failed to start session: {error_msg}", OutputStyle.ERROR)'
    ),
    (
        'print(f"\\033[32m{context_msg} $ {original_cmd_for_msg}\\n{output}\\033[0m")',
        'sync_send_output(f"{context_msg} $ {original_cmd_for_msg}\\n{output}", OutputStyle.SUCCESS)'
    ),
    (
        'print(f"\\033[33m{context_msg} $ {original_cmd_for_msg}\\nTIMEOUT\\n{error_output}\\033[0m")',
        'sync_send_output(f"{context_msg} $ {original_cmd_for_msg}\\nTIMEOUT\\n{error_output}", OutputStyle.WARNING)'
    ),
    (
        'print(color(error_msg, fg="red"))',
        'sync_send_output(error_msg, OutputStyle.ERROR)'
    ),
]

for old, new in replacements:
    # Handle the string correctly with newline matching
    old_actual = old.replace('\\n', '\n')
    text = text.replace(old_actual, new)

# Also regex match for any standalone print(color( statements missed
text = re.sub(r'print\(color\((.*?), fg="yellow"\)\)', r'sync_send_output(\1, OutputStyle.WARNING)', text)
text = re.sub(r'print\(color\((.*?), fg="red"\)\)', r'sync_send_output(\1, OutputStyle.ERROR)', text)
text = re.sub(r'print\(color\((.*?), fg="green"\)\)', r'sync_send_output(\1, OutputStyle.SUCCESS)', text)

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(text)

print("Replacements complete!")
