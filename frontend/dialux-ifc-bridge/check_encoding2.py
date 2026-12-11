import os

with open('src/components/Workspace.tsx', 'rb') as f:
    content = f.read()

print(f'File size: {len(content)} bytes')
print(f'First 10 bytes: {content[:10]}')
print(f'Last 10 bytes: {content[-10:]}')

# Check for BOM
if content.startswith(b'\xef\xbb\xbf'):
    print('UTF-8 BOM detected')
elif content.startswith(b'\xff\xfe') or content.startswith(b'\xfe\xff'):
    print('UTF-16 BOM detected')

# Try decoding
try:
    text = content.decode('utf-8')
    lines = text.split('\n')
    print(f'Decoded as UTF-8: {len(lines)} lines')
    for i, line in enumerate(lines[-10:], len(lines)-9):
        print(f'{len(lines)-9+i}: {line[:80]}')
except UnicodeDecodeError as e:
    print(f'UTF-8 decode error: {e}')

try:
    text = content.decode('utf-16')
    lines = text.split('\n')
    print(f'Decoded as UTF-16: {len(lines)} lines')
except UnicodeDecodeError as e:
    print(f'UTF-16 decode error: {e}')