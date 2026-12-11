import os

with open('src/components/Header.tsx', 'rb') as f:
    content = f.read()

# Check for emoji characters
emoji_chars = [b'\xf0\x9f\x93\xa6', b'\xf0\x9f\x94\x97', b'\xf0\x9f\x8f\x97', b'\xf0\x9f\x8c\x8f', b'\xf0\x9f\x93\x8a']
for emoji in emoji_chars:
    pos = content.find(emoji)
    if pos >= 0:
        print(f"Found emoji {emoji} at position {pos}")

# Check for non-ASCII
non_ascii = [(i, b) for i, b in enumerate(content) if b > 127]
if non_ascii:
    print(f"Non-ASCII bytes found at positions: {non_ascii[:20]}")
else:
    print("No non-ASCII bytes found in Header.tsx")

# Check the whole project for non-ASCII
print("\nChecking all .tsx files...")
for root, dirs, files in os.walk('src'):
    for f in files:
        if f.endswith('.tsx') or f.endswith('.ts'):
            path = os.path.join(root, f)
            with open(path, 'rb') as f:
                content = f.read()
            non_ascii = [(i, b) for i, b in enumerate(content) if b > 127]
            if non_ascii:
                print(f"{path}: Non-ASCII at {non_ascii[:10]}")