import os

with open('src/components/Workspace.tsx', 'rb') as f:
    content = f.read()

# Check the stagesConfig area
stages_config_pos = content.find(b'stagesConfig')
if stages_config_pos >= 0:
    print(f"stagesConfig found at position {stages_config_pos}")
    print(f"Context: {content[stages_config_pos:stages_config_pos+500]}")
else:
    print("stagesConfig not found")

# Check for emoji characters
emoji_chars = [b'\xf0\x9f\x93\xa6', b'\xf0\x9f\x94\x97', b'\xf0\x9f\x8f\x97', b'\xf0\x9f\x8c\x8f', b'\xf0\x9f\x93\x8a']
for emoji in emoji_chars:
    pos = content.find(emoji)
    if pos >= 0:
        print(f"Found emoji {emoji} at position {pos}")

# Check for non-ASCII in the stagesConfig area
if stages_config_pos >= 0:
    context = content[stages_config_pos:stages_config_pos+500]
    for i, b in enumerate(context):
        if b > 127:
            print(f"Non-ASCII at offset {stages_config_pos + i}: byte={b} char={chr(b) if b < 256 else '?'}")