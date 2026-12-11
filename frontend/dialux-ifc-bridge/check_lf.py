import os

with open('src/components/Workspace.tsx', 'rb') as f:
    content = f.read()

# Check for LF (0x0a) and CR (0x0d)
lf_count = content.count(b'\n')
cr_count = content.count(b'\r')
crlf_count = content.count(b'\r\n')

print(f'LF (\\n): {lf_count}')
print(f'CR (\\r): {cr_count}')
print(f'CRLF (\\r\\n): {crlf_count}')

# Check first 200 bytes
print(f'First 200 bytes: {content[:200]}')

# Check for LF at specific positions
lf_positions = [i for i, b in enumerate(content) if b == 0x0a]
print(f'LF positions (first 20): {lf_positions[:20]}')