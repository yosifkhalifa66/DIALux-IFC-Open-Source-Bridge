import os

with open('src/components/Workspace.tsx', 'rb') as f:
    content = f.read()

print(f'First 3 bytes: {content[:3]}')
print(f'Has BOM: {content.startswith(b"\xef\xbb\xbf")}')

# Check if there are any null bytes
null_pos = content.find(b'\x00')
if null_pos >= 0:
    print(f'Null byte at position: {null_pos}')
else:
    print('No null bytes found')

# Check for any control characters
control_chars = [(i, b) for i, b in enumerate(content) if b < 32 and b not in (9, 10, 13)]
if control_chars:
    print(f'Control characters found: {control_chars[:20]}')
else:
    print('No control characters found')