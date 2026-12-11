import os

def check_file(path):
    with open(path, 'rb') as f:
        content = f.read()
    
    non_ascii = [(i, b) for i, b in enumerate(content) if b > 127]
    if non_ascii:
        print(f"\n{path}: {len(non_ascii)} non-ASCII bytes")
        for pos, byte in non_ascii[:20]:
            context_start = max(0, pos - 20)
            context_end = min(len(content), pos + 20)
            context = content[context_start:context_end]
            try:
                context_str = context.decode('utf-8', errors='replace')
            except:
                context_str = str(context)
            print(f"  Pos {pos}: byte={byte} (0x{byte:02x}) context={repr(context_str)}")

for root, dirs, files in os.walk('src'):
    for f in files:
        if f.endswith('.tsx') or f.endswith('.ts'):
            check_file(os.path.join(root, f))