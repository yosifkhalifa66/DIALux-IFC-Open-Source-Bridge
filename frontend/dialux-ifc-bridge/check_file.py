import os

# Check Workspace.tsx
with open('src/components/Workspace.tsx', 'r') as f:
    lines = f.readlines()
print(f'Workspace.tsx has {len(lines)} lines')
for i, line in enumerate(lines[-20:], len(lines)-19):
    print(f'{i}: {repr(line)}')

# Check Header.tsx
with open('src/components/Header.tsx', 'r') as f:
    lines = f.readlines()
print(f'\nHeader.tsx has {len(lines)} lines')
for i, line in enumerate(lines[20:50], 21):
    print(f'{i}: {repr(line)}')