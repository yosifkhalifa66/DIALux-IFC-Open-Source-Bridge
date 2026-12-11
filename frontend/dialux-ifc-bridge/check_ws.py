import os

with open('src/components/Workspace.tsx', 'rb') as f:
    content = f.read()

print(f'File size: {len(content)} bytes')
print(f'Lines: {len(content.split(b"\\n"))}')
print('Last 20 lines:')
for i, line in enumerate(content.split(b'\n')[-20:], len(content.split(b'\n'))-19):
    print(f'{i}: {line[:100]}')