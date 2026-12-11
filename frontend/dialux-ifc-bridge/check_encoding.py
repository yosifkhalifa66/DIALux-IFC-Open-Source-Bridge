import os

with open('src/components/Workspace.tsx', 'rb') as f:
    content = f.read()

print(f'File size: {len(content)} bytes')
print(f'First 500 bytes: {content[:500]}')
print('---')
print(content[-500:])

# Check for non-ASCII bytes
non_ascii = [(i, b) for i, b in enumerate(content) if b > 127]
if non_ascii:
    print(f'\nNon-ASCII bytes found at positions: {non_ascii[:20]}')
else:
    print('\nNo non-ASCII bytes found')

# Check line endings
lines = content.split(b'\n')
print(f'\nNumber of lines: {len(lines)}')
for i, line in enumerate(lines[-20:], len(lines)-19):
    print(f'{i}: {line[:100]}')