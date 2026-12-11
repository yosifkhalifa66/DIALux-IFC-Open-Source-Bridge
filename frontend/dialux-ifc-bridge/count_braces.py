with open('src/components/Workspace.tsx', 'r') as f:
    content = f.read()

# Count braces
open_braces = content.count('{')
close_braces = content.count('}')
print(f'Open braces: {open_braces}')
print(f'Close braces: {close_braces}')
print(f'Balance: {open_braces - close_braces}')

# Find the function definition
func_start = content.find('export function Workspace')
if func_start >= 0:
    print(f'Function starts at: {func_start}')
    # Count braces from function start
    func_content = content[func_start:]
    open_b = func_content.count('{')
    close_b = func_content.count('}')
    print(f'Function open braces: {open_b}')
    print(f'Function close braces: {close_b}')
    print(f'Function balance: {open_b - close_b}')

# Check the last few lines
lines = content.split('\n')
for i, line in enumerate(lines[-10:], len(lines)-9):
    print(f'{len(lines)-9+i}: {repr(line)}')